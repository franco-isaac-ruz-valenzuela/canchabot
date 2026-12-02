"""Trazas sin contenido de usuarios y métricas reproducibles de CanchaBot.

Una línea JSONL representa un turno completo. El almacenamiento local es para
el taller; no constituye una plataforma distribuida de telemetría.
"""
from collections import Counter, defaultdict
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timezone
from pathlib import Path
import hashlib
import json
import math
import os
import re
import sys
import threading
import time
import uuid

VERSION = 1
BASE = Path(__file__).parent
ACTUAL = ContextVar('traza_canchabot', default=None)
_escritura = threading.Lock()
MAX_ARCHIVO = 10_000_000
MAX_EVENTOS = 150
MAX_IMPORTACION = 5_000_000
_aviso_emitido = False


def etiqueta(valor):
    """Solo etiquetas técnicas; nunca usar este campo para texto del cliente."""
    return re.sub(r'[^a-zA-Z0-9_.:/-]', '_', str(valor))[:100]


def ruta_viva():
    return Path(os.environ.get('OBSERVABILIDAD_ARCHIVO', str(BASE / 'output/observabilidad/ejecuciones.jsonl')))


def guardar(registro, archivo):
    global _aviso_emitido
    datos = (json.dumps(registro, ensure_ascii=False, allow_nan=False) + '\n').encode('utf-8')
    try:
        with _escritura:
            archivo = Path(archivo)
            archivo.parent.mkdir(parents=True, exist_ok=True)
            if archivo.exists() and archivo.stat().st_size + len(datos) > MAX_ARCHIVO:
                anterior = archivo.with_suffix('.anterior.jsonl')
                os.replace(archivo, anterior)
            fd = os.open(archivo, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
            try:
                os.write(fd, datos)
            finally:
                os.close(fd)
        return True
    except OSError:
        if not _aviso_emitido:
            print('Observabilidad: no se pudo guardar la traza local.', file=sys.stderr)
            _aviso_emitido = True
        return False


class Traza:
    def __init__(self, escenario='interactivo', caso='turno', modo='sin_clasificar', archivo=None):
        self.inicio = time.perf_counter()
        self.cpu = time.process_time()
        self.lock = threading.Lock()
        self.archivo = archivo
        self.datos = {'version': VERSION, 'trace_id': uuid.uuid4().hex,
                      'fecha': datetime.now(timezone.utc).isoformat(),
                      'escenario': etiqueta(escenario), 'caso': etiqueta(caso),
                      'modo': etiqueta(modo), 'modelo': 'sin_modelo', 'estado': 'ok',
                      'eventos': [], 'evaluacion': None}

    def modo(self, modo, modelo=None):
        self.datos['modo'] = etiqueta(modo)
        if modelo is not None:
            self.datos['modelo'] = etiqueta(modelo)

    def evaluar(self, comprobaciones):
        if not comprobaciones or any(type(v) is not bool for v in comprobaciones.values()):
            raise ValueError('La evaluación requiere comprobaciones booleanas.')
        self.datos['evaluacion'] = {etiqueta(k): v for k, v in comprobaciones.items()}

    @contextmanager
    def paso(self, tipo, nombre):
        comienzo = time.perf_counter()
        evento = {'span_id': uuid.uuid4().hex[:16], 'tipo': etiqueta(tipo),
                  'nombre': etiqueta(nombre), 'inicio_ms': round((comienzo - self.inicio)*1000, 3),
                  'estado': 'ok', 'error_tipo': None}
        try:
            yield evento
        except Exception as error:
            evento.update(estado='error', error_tipo=etiqueta(type(error).__name__))
            raise
        finally:
            evento['duracion_ms'] = round((time.perf_counter()-comienzo)*1000, 3)
            with self.lock:
                if len(self.datos['eventos']) < MAX_EVENTOS:
                    self.datos['eventos'].append(evento)

    def cerrar(self, error=None):
        self.datos['duracion_ms'] = round((time.perf_counter()-self.inicio)*1000, 3)
        self.datos['cpu_proceso_ms'] = round((time.process_time()-self.cpu)*1000, 3)
        if error is not None:
            self.datos.update(estado='error', error_tipo=etiqueta(type(error).__name__))
        self.datos['eventos'].sort(key=lambda e: e['inicio_ms'])
        modelos = [e for e in self.datos['eventos'] if e['tipo'] == 'modelo']
        completos = all(e.get('tokens') is not None for e in modelos)
        self.datos['tokens'] = sum(e['tokens']['total'] for e in modelos) if completos else None
        self.datos['llamadas_modelo'] = len(modelos)
        self.datos['errores_eventos'] = sum(e['estado'] == 'error' for e in self.datos['eventos'])
        # La firma compara decisiones y comprobaciones; excluye tiempos, IDs y texto.
        firma = {'pasos': [(e['nombre'], e['estado']) for e in self.datos['eventos'] if e['tipo'] == 'herramienta'],
                 'evaluacion': self.datos['evaluacion'], 'estado': self.datos['estado']}
        self.datos['firma'] = hashlib.sha256(json.dumps(firma, sort_keys=True).encode()).hexdigest()[:16]
        if self.archivo is not None:
            self.datos['persistida'] = True
            if not guardar(self.datos, self.archivo):
                self.datos['persistida'] = False


@contextmanager
def trazar(escenario='interactivo', caso='turno', modo='sin_clasificar', archivo=None, persistir=True):
    existente = ACTUAL.get()
    if existente is not None:
        yield existente
        return
    nube = bool(os.environ.get('VERCEL') or os.environ.get('K_SERVICE'))
    activo = os.environ.get('OBSERVABILIDAD_ACTIVA', 'false' if nube else 'true').lower() == 'true'
    destino = (archivo if archivo is not None else ruta_viva()) if persistir and activo else None
    traza = Traza(escenario, caso, modo, destino)
    token = ACTUAL.set(traza)
    fallo = None
    try:
        yield traza
    except Exception as error:
        fallo = error
        raise
    finally:
        try:
            traza.cerrar(fallo)
        finally:
            ACTUAL.reset(token)


def fijar_modo(modo, modelo=None):
    if ACTUAL.get() is not None:
        ACTUAL.get().modo(modo, modelo)


@contextmanager
def paso(tipo, nombre):
    traza = ACTUAL.get()
    if traza is None:
        yield {}
    else:
        with traza.paso(tipo, nombre) as evento:
            yield evento


def uso_mensaje(mensaje):
    uso = getattr(mensaje, 'usage_metadata', None)
    if isinstance(uso, dict) and all(type(uso.get(k)) is int and uso[k] >= 0 for k in ('input_tokens', 'output_tokens', 'total_tokens')):
        return {'entrada': uso['input_tokens'], 'salida': uso['output_tokens'], 'total': uso['total_tokens']}
    return None


def numero(valor, minimo=0):
    return type(valor) in (int, float) and math.isfinite(valor) and valor >= minimo


def validar_traza(r):
    """Valida y proyecta campos conocidos; descarta cualquier contenido adicional."""
    if not isinstance(r, dict) or type(r.get('version')) is not int or r['version'] != VERSION:
        raise ValueError('Versión de traza inválida.')
    if not re.fullmatch('[a-f0-9]{32}', str(r.get('trace_id', ''))):
        raise ValueError('trace_id inválido.')
    try:
        fecha = datetime.fromisoformat(r['fecha'])
        if fecha.tzinfo is None:
            raise ValueError()
    except (KeyError, TypeError, ValueError):
        raise ValueError('Fecha con zona horaria requerida.') from None
    for campo in ('duracion_ms', 'cpu_proceso_ms'):
        if not numero(r.get(campo)):
            raise ValueError('Duración inválida.')
    if r.get('estado') not in ('ok', 'error'):
        raise ValueError('Estado inválido.')
    ev = r.get('evaluacion')
    if ev is not None and (not isinstance(ev, dict) or not ev or len(ev) > 30 or any(type(v) is not bool for v in ev.values())):
        raise ValueError('Evaluación inválida.')
    eventos = r.get('eventos')
    if not isinstance(eventos, list) or len(eventos) > MAX_EVENTOS:
        raise ValueError('Lista de eventos inválida.')
    limpios = []
    for e in eventos:
        if not isinstance(e, dict) or e.get('tipo') not in ('modelo', 'herramienta', 'sistema') or e.get('estado') not in ('ok', 'error'):
            raise ValueError('Evento inválido.')
        if not numero(e.get('inicio_ms')) or not numero(e.get('duracion_ms')):
            raise ValueError('Tiempo de evento inválido.')
        tokens = e.get('tokens')
        if tokens is not None and (not isinstance(tokens, dict) or any(type(tokens.get(k)) is not int or tokens[k] < 0 for k in ('entrada', 'salida', 'total')) or tokens['total'] != tokens['entrada'] + tokens['salida']):
            raise ValueError('Uso de tokens inválido.')
        if tokens is not None:
            tokens = {k: tokens[k] for k in ('entrada', 'salida', 'total')}
        limpios.append({'span_id': etiqueta(e.get('span_id', '')), 'tipo': e['tipo'],
                        'nombre': etiqueta(e.get('nombre', '')), 'estado': e['estado'],
                        'inicio_ms': e['inicio_ms'], 'duracion_ms': e['duracion_ms'],
                        'error_tipo': etiqueta(e['error_tipo']) if e.get('error_tipo') else None,
                        'tokens': tokens})
    modelos = [e for e in limpios if e['tipo'] == 'modelo']
    total = sum(e['tokens']['total'] for e in modelos) if all(e['tokens'] is not None for e in modelos) else None
    limpio = {k: r[k] for k in ('version', 'trace_id', 'fecha', 'duracion_ms', 'cpu_proceso_ms', 'estado')}
    limpio.update({k: etiqueta(r.get(k, 'sin_clasificar')) for k in ('escenario', 'caso', 'modo', 'modelo')})
    limpio.update(eventos=limpios, evaluacion={etiqueta(k): v for k, v in ev.items()} if ev else None,
                  tokens=total, llamadas_modelo=len(modelos), errores_eventos=sum(e['estado'] == 'error' for e in limpios))
    firma = {'pasos': [(e['nombre'], e['estado']) for e in limpios if e['tipo'] == 'herramienta'],
             'evaluacion': limpio['evaluacion'], 'estado': limpio['estado']}
    limpio['firma'] = hashlib.sha256(json.dumps(firma, sort_keys=True).encode()).hexdigest()[:16]
    if r.get('error_tipo'):
        limpio['error_tipo'] = etiqueta(r['error_tipo'])
    return limpio


def leer_jsonl(contenido):
    if len(contenido.encode('utf-8')) > MAX_IMPORTACION:
        raise ValueError('Máximo 5 MB por importación.')
    lineas = [l for l in contenido.splitlines() if l.strip()]
    if len(lineas) > 2000:
        raise ValueError('Máximo 2000 trazas por importación.')
    resultado, ids = [], set()
    for i, linea in enumerate(lineas, 1):
        try:
            r = validar_traza(json.loads(linea))
        except (ValueError, TypeError, KeyError, OverflowError):
            raise ValueError(f'Traza inválida en línea {i}.') from None
        if r['trace_id'] in ids:
            raise ValueError(f'trace_id duplicado en línea {i}.')
        ids.add(r['trace_id'])
        resultado.append(r)
    return resultado


def percentil(valores, p):
    if not valores:
        return None
    return sorted(valores)[max(0, math.ceil(p*len(valores))-1)]


def metricas(registros):
    n = len(registros)
    evaluadas = [r for r in registros if r['evaluacion'] is not None]
    grupos = defaultdict(list)
    for r in evaluadas:
        grupos[(r['escenario'], r['caso'], r['modo'], r['modelo'])].append(r['firma'])
    repetidos = [v for v in grupos.values() if len(v) >= 2]
    con_tokens = [r for r in registros if r['tokens'] is not None]
    latencias = [r['duracion_ms'] for r in registros]
    return {'ejecuciones': n, 'evaluadas': len(evaluadas),
            'precision_reglas_pct': 100*sum(all(r['evaluacion'].values()) for r in evaluadas)/len(evaluadas) if evaluadas else None,
            'consistencia_pct': 100*sum(Counter(v).most_common(1)[0][1] for v in repetidos)/sum(map(len, repetidos)) if repetidos else None,
            'grupos_repetidos': len(repetidos),
            'error_ejecucion_pct': 100*sum(r['estado'] == 'error' for r in registros)/n if n else None,
            'error_evento_pct': 100*sum(r['errores_eventos'] for r in registros)/sum(len(r['eventos']) for r in registros) if any(r['eventos'] for r in registros) else None,
            'latencia_media_ms': sum(latencias)/n if n else None,
            'latencia_p95_ms': percentil(latencias, .95),
            'tokens_conocidos': sum(r['tokens'] for r in con_tokens),
            'cobertura_tokens_pct': 100*len(con_tokens)/n if n else None,
            'cpu_proceso_media_ms': sum(r['cpu_proceso_ms'] for r in registros)/n if n else None}


def resumen(registros):
    grupos = defaultdict(list)
    for r in registros:
        grupos[(r['escenario'], r['modo'], r['modelo'])].append(r)
    return {'total': metricas(registros), 'escenarios': [dict(escenario=k[0], modo=k[1], modelo=k[2], **metricas(v)) for k, v in sorted(grupos.items())]}

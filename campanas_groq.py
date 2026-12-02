"""Campañas locales del agente real, sin acceso a reservas de producción."""
from datetime import datetime, timezone
from pathlib import Path
import json
import os
import shutil
import threading
import uuid
from observabilidad import BASE, leer_jsonl, resumen

_lock = threading.Lock()
_estado = {'estado': 'inactiva', 'completadas': 0, 'total': 0}
ESCENARIOS = ('libre', 'ocupado', 'datos_insuficientes', 'fallo_herramienta', 'herramienta_lenta')


def estado():
    with _lock:
        return dict(_estado)


def iniciar(escenario='todos', repeticiones=2):
    if escenario not in ('todos',) + ESCENARIOS or type(repeticiones) is not int or repeticiones not in (1, 2):
        raise ValueError('Selecciona un escenario válido y una o dos repeticiones.')
    escenarios = ESCENARIOS if escenario == 'todos' else (escenario,)
    with _lock:
        if _estado['estado'] == 'ejecutando':
            raise RuntimeError('Ya hay una campaña Groq en ejecución.')
        _estado.clear()
        _estado.update(estado='ejecutando', id=uuid.uuid4().hex, completadas=0,
                       total=len(escenarios)*repeticiones, escenario=escenario, error_tipo=None)
        identificador = _estado['id']
    threading.Thread(target=_ejecutar, args=(identificador, escenarios, repeticiones), daemon=True).start()
    return estado()


def _actualizar(**datos):
    with _lock:
        _estado.update(datos)


def _publicar(carpeta, reporte):
    real = BASE / 'docs/evidencias/ep3/real'
    real.mkdir(parents=True, exist_ok=True)
    datos = (carpeta / 'ejecuciones.jsonl').read_bytes()
    temporal = real / 'ejecuciones.nueva.jsonl'
    temporal.write_bytes(datos)
    os.replace(temporal, real / 'ejecuciones.jsonl')
    texto = json.dumps(reporte, ensure_ascii=False, indent=2) + '\n'
    (carpeta / 'resumen.json').write_text(texto, encoding='utf-8')
    temporal_resumen = real / 'resumen.nuevo.json'
    temporal_resumen.write_text(texto, encoding='utf-8')
    os.replace(temporal_resumen, real / 'resumen.json')


def _ejecutar(identificador, escenarios, repeticiones):
    try:
        from configuracion import cargar
        from escenarios_ep3 import ejecutar
        cargar()
        if not os.environ.get('GROQ_API_KEY'):
            _actualizar(estado='error', error_tipo='GroqNoConfigurado')
            return
        if os.environ.get('OBSERVABILIDAD_ACTIVA', 'true').lower() != 'true':
            _actualizar(estado='error', error_tipo='ObservabilidadDesactivada')
            return
        real = BASE / 'docs/evidencias/ep3/real'
        carpeta = real / 'campanas' / identificador
        carpeta.mkdir(parents=True, exist_ok=False)
        archivo = carpeta / 'ejecuciones.jsonl'
        if (real / 'ejecuciones.jsonl').exists():
            historico = real / 'historico'
            historico.mkdir(exist_ok=True)
            shutil.copy2(real / 'ejecuciones.jsonl', historico / f'antes-{identificador}.jsonl')
        correctas = True
        completadas = 0
        for tipo in escenarios:
            for _ in range(repeticiones):
                _actualizar(escenario_actual=tipo)
                r = ejecutar(tipo, 'groq', archivo)
                if not r or not r.get('persistida'):
                    raise OSError('No se pudo conservar la traza.')
                completadas += 1
                correcto = r['estado'] == 'ok' and bool(r['evaluacion']) and all(r['evaluacion'].values())
                correctas = correctas and correcto
                interrumpida = r['estado'] == 'error'
                registros = leer_jsonl(archivo.read_text(encoding='utf-8'))
                reporte = {'fecha_utc': datetime.now(timezone.utc).isoformat(), 'campana_id': identificador,
                           'proveedor': 'groq', 'completadas': completadas, 'total': len(escenarios)*repeticiones,
                           'estado': 'interrumpida' if interrumpida else 'en_progreso',
                           'alcance': 'Agente y modelo Groq reales; escenarios con SQLite temporal y datos ficticios. Sin correo, pagos ni reservas de producción.',
                           'resumen': resumen(registros)}
                _publicar(carpeta, reporte)
                _actualizar(completadas=completadas, tokens= reporte['resumen']['total']['tokens_conocidos'])
                if interrumpida:
                    _actualizar(estado='error', error_tipo=r.get('error_tipo', 'ErrorProveedor'))
                    return
        reporte['estado'] = 'completada' if correctas else 'completada_con_hallazgos'
        _publicar(carpeta, reporte)
        _actualizar(estado=reporte['estado'])
    except Exception as error:
        _actualizar(estado='error', error_tipo=type(error).__name__)

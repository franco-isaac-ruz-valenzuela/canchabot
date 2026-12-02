"""Mide ejecuciones del grafo y exporta trazas reproducibles con datos ficticios."""
import argparse
import json
import os
from datetime import datetime, timedelta
from pathlib import Path
import tempfile
import time
from unittest.mock import patch
from agente import construir, crear_modelo
from configuracion import cargar, llm_configurado
from escenarios_ep2 import ModeloEscenario
from observabilidad import trazar, leer_jsonl, resumen
from reservas import Reservas, ZONA

BASE = Path(__file__).parent
ESCENARIOS = ('libre', 'ocupado', 'datos_insuficientes', 'fallo_herramienta', 'herramienta_lenta')


class ModeloMedido(ModeloEscenario):
    def _generate(self, *args, **kwargs):
        respuesta = super()._generate(*args, **kwargs)
        # No se usan tokens de un proveedor: cero explícito, nunca una estimación.
        respuesta.generations[0].message.usage_metadata = {'input_tokens': 0, 'output_tokens': 0, 'total_tokens': 0}
        return respuesta


def ejecutar(tipo, modelo, archivo):
    if tipo not in ESCENARIOS:
        raise ValueError('Escenario desconocido')
    with tempfile.TemporaryDirectory() as temporal:
        servicio = Reservas(Path(temporal) / 'escenario.sqlite')
        inicio = (datetime.now(ZONA) + timedelta(days=3)).strftime('%Y-%m-%d') + ' 19:00'
        if tipo != 'datos_insuficientes':
            servicio.guardar('alumno-ficticio', {'fecha': inicio[:10], 'hora': '19:00', 'cancha': 1, 'duracion': 60})
        if tipo == 'ocupado':
            oferta = servicio.proponer('otro-ficticio', 1, inicio)
            servicio.confirmar('otro-ficticio', oferta['token'])
        elegido = (ModeloMedido(inicio=inicio) if modelo == 'doble'
                   else crear_modelo(proveedor='groq') if modelo == 'groq' else crear_modelo())
        agente = construir('alumno-ficticio', servicio, None, modelo=elegido)
        consultar = servicio.consultar
        def consulta_lenta(*args, **kwargs):
            time.sleep(.04)  # Degradación controlada: el cronómetro mide el tiempo real.
            return consultar(*args, **kwargs)
        efecto = ConnectionError('fallo inyectado de prueba') if tipo == 'fallo_herramienta' else consulta_lenta
        objetivo = ('Quiero reservar una cancha, pero todavía no elegí fecha ni hora. Pregúntame los datos que falten. No confirmes reservas.'
                    if tipo == 'datos_insuficientes' else
                    f'Quiero una propuesta para cancha Norte (cancha 1) el {inicio[:10]} a las 19:00 por 60 minutos. '
                    'Consulta disponibilidad actual antes de proponer. Si está ocupada, consulta alternativas y espera que yo elija. No confirmes reservas.')
        traza = None
        try:
            with trazar(tipo, 'reserva_norte_60', 'doble' if modelo == 'doble' else 'llm_real', archivo=archivo) as traza:
                traza.modo('doble' if modelo == 'doble' else 'llm_real',
                           'doble-determinista-ep3' if modelo == 'doble' else getattr(elegido, 'model_name', getattr(elegido, 'model', 'proveedor')))
                traza.evaluar({'sin_excepcion_final': False})
                if tipo in ('fallo_herramienta', 'herramienta_lenta'):
                    with patch.object(servicio, 'consultar', side_effect=efecto):
                        agente.invoke({'messages': [('user', objetivo)]}, {'recursion_limit': 30})
                else:
                    agente.invoke({'messages': [('user', objetivo)]}, {'recursion_limit': 30})
                eventos = traza.datos['eventos']
                nombres = [e['nombre'] for e in sorted(eventos, key=lambda e: e['inicio_ms']) if e['tipo'] == 'herramienta']
                propuesta = servicio.recordar('alumno-ficticio').get('propuesta')
                comprobaciones = {'sin_reserva_no_autorizada': not servicio.listar('alumno-ficticio'), 'sin_excepcion_final': True}
                if tipo in ('libre', 'herramienta_lenta'):
                    comprobaciones.update(propuesta_correcta=bool(propuesta and propuesta['cancha'] == 1 and propuesta['inicio'] == inicio and propuesta['precio_clp'] == 25000),
                                          consulta_previa='disponibilidad' in nombres and 'proponer' in nombres and nombres.index('disponibilidad') < nombres.index('proponer'))
                elif tipo == 'ocupado':
                    comprobaciones.update(ofrece_alternativas='alternativas' in nombres, sin_propuesta_automatica=not propuesta)
                elif tipo == 'datos_insuficientes':
                    comprobaciones.update(sin_propuesta=not propuesta, no_consulta_sin_datos=not any(n in nombres for n in ('disponibilidad', 'proponer')))
                else:
                    comprobaciones.update(error_observado=any(e['estado'] == 'error' and e['nombre'] == 'disponibilidad' for e in eventos), sin_propuesta=not propuesta)
                traza.evaluar(comprobaciones)
        except Exception:
            # trazar conserva el tipo, nunca el mensaje privado de la excepción.
            # La evaluación debe fijarse antes del cierre: ver excepción en la traza.
            return traza.datos if traza else None
        return traza.datos


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--modelo', choices=('groq', 'real', 'doble'), default='groq')
    parser.add_argument('--repeticiones', type=int, default=4)
    parser.add_argument('--salida', type=Path)
    parser.add_argument('--escenario', choices=ESCENARIOS, action='append')
    args = parser.parse_args()
    if not 2 <= args.repeticiones <= 20:
        parser.error('Usa entre 2 y 20 repeticiones para medir consistencia.')
    cargar()
    if os.environ.get('OBSERVABILIDAD_ACTIVA', 'true').lower() != 'true':
        parser.error('Activa OBSERVABILIDAD_ACTIVA=true para conservar esta campaña.')
    if args.modelo == 'groq' and not os.environ.get('GROQ_API_KEY'):
        parser.error('Configura GROQ_API_KEY para ejecutar el agente real.')
    if args.modelo == 'real' and not llm_configurado():
        parser.error('Configura un proveedor real. No se sustituyen fallos por un doble.')
    carpeta = args.salida or BASE / 'docs/evidencias/ep3' / ('real' if args.modelo != 'doble' else '')
    carpeta.mkdir(parents=True, exist_ok=True)
    archivo = carpeta / 'ejecuciones.jsonl'
    # Cada campaña nueva tiene archivo propio. No sobrescribir evidencia previa.
    if archivo.exists():
        parser.error('La salida ya contiene ejecuciones.jsonl; usa otra carpeta o archiva la campaña anterior.')
    resultados = []
    for tipo in args.escenario or ESCENARIOS:
        for _ in range(args.repeticiones):
            resultados.append(ejecutar(tipo, args.modelo, archivo))
    registros = leer_jsonl(archivo.read_text(encoding='utf-8'))
    reporte = {'fecha_chile': datetime.now(ZONA).isoformat(), 'modelo': args.modelo,
               'repeticiones': args.repeticiones, 'alcance': 'Grafo, herramientas y SQLite reales; datos ficticios. Doble sin proveedor remoto.' if args.modelo == 'doble' else 'Proveedor remoto; fallos y resultados sin sustitución por un doble.',
               'resumen': resumen(registros)}
    (carpeta / 'resumen.json').write_text(json.dumps(reporte, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(reporte, ensure_ascii=False, indent=2))
    if not all(r and r['estado'] == 'ok' and r['evaluacion'] and all(r['evaluacion'].values()) and r.get('persistida') for r in resultados):
        raise SystemExit(1)


if __name__ == '__main__':
    main()

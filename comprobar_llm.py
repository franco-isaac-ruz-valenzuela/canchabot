"""Prueba opcional del proveedor configurado con datos ficticios y base temporal."""
import json
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from langchain_core.messages import ToolMessage
from agente import construir, crear_modelo
from configuracion import cargar, llm_configurado, proveedor_llm
from memoria_semantica import guardar_experiencia
from reservas import Reservas, ZONA


def main():
    cargar()
    base = Path(__file__).parent
    if not llm_configurado():
        raise SystemExit('Falta configurar el proveedor. Esta prueba requiere internet y puede consumir API.')
    with tempfile.TemporaryDirectory(dir=base) as carpeta:
        servicio = Reservas(Path(carpeta) / 'llm.sqlite')
        guardar_experiencia(servicio, 'evaluacion-ficticia', 'Prefiero reservar cancha Norte por la noche')
        fecha = (datetime.now(ZONA) + timedelta(days=3)).strftime('%Y-%m-%d')
        agente = construir('evaluacion-ficticia', servicio, None, modelo=crear_modelo())
        try:
            resultado = agente.invoke({'messages': [('user',
                f'Quiero una propuesta para cancha Norte el {fecha} a las 19:00 por 60 minutos. '
                'Consulta mis preferencias anteriores y comprueba disponibilidad actual. No confirmes la reserva.')]},
                {'recursion_limit': 30})
            herramientas = [{'nombre': m.name, 'resultado': json.loads(m.content)}
                            for m in resultado['messages'] if isinstance(m, ToolMessage)]
            nombres = [m['nombre'] for m in herramientas]
            propuesta = servicio.recordar('evaluacion-ficticia').get('propuesta')
            correcto = bool(propuesta and 'proponer' in nombres and
                            ('experiencias' in nombres or any(h['nombre'] == 'planificar' and h['resultado'].get('experiencias') for h in herramientas))
                            and not servicio.listar('evaluacion-ficticia'))
            reporte = {'fecha_chile': datetime.now(ZONA).isoformat(), 'proveedor': proveedor_llm(),
                       'correcto': correcto, 'herramientas': herramientas,
                       'respuesta': resultado['messages'][-1].content, 'reservas_guardadas': len(servicio.listar('evaluacion-ficticia')),
                       'alcance': 'Un turno real con proveedor remoto, datos ficticios, SQLite temporal. No valida calidad general.'}
        except Exception as error:
            reporte = {'fecha_chile': datetime.now(ZONA).isoformat(), 'proveedor': proveedor_llm(),
                       'correcto': False, 'tipo_error': type(error).__name__,
                       'alcance': 'Prueba remota no completada. Sin detalles privados del proveedor.'}
    destino = base / 'docs' / 'evidencias' / 'llm_real.json'
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(reporte, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps({'correcto': reporte['correcto'], 'proveedor': reporte['proveedor'],
                      'tipo_error': reporte.get('tipo_error')}, ensure_ascii=True))
    raise SystemExit(0 if reporte['correcto'] else 1)


if __name__ == '__main__':
    main()

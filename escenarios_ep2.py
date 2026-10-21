"""Ejecuta el grafo real con un doble de modelo, herramientas y SQLite reales.

Sin red ni credenciales. El doble decide ramas por resultados de herramientas.
Sirve para verificar orquestación; no mide razonamiento de un LLM remoto.
"""
import argparse
import json
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from agente import construir
from reservas import Reservas, ZONA


class ModeloEscenario(BaseChatModel):
    inicio: str

    @property
    def _llm_type(self):
        return 'doble-determinista-ep2'

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        ultimo = messages[-1]
        herramienta, argumentos = None, {}
        texto = ''
        if not isinstance(ultimo, ToolMessage):
            herramienta, argumentos = 'planificar', {'objetivo': 'reservar cancha'}
        else:
            dato = json.loads(ultimo.content)
            if dato.get('error') if isinstance(dato, dict) else False:
                texto = 'La consulta falló. Necesito corregir los datos o intentar en otro momento.'
            elif ultimo.name == 'planificar':
                if dato['datos_faltantes']:
                    texto = 'Necesito ' + dato['datos_faltantes'][0] + ' antes de consultar.'
                else:
                    herramienta, argumentos = 'disponibilidad', {'cancha': 1, 'inicio': self.inicio, 'duracion': 60}
            elif ultimo.name == 'disponibilidad':
                herramienta = 'proponer' if dato['disponible'] else 'alternativas'
                argumentos = {'inicio': self.inicio, 'duracion': 60}
                if dato['disponible']:
                    argumentos['cancha'] = 1
            elif ultimo.name == 'alternativas':
                texto = f'El horario está ocupado. Encontré {len(dato)} alternativas. Elige una antes de continuar.'
            elif ultimo.name == 'proponer':
                texto = f'Propuesta por {dato["precio_clp"]} CLP. Falta tu confirmación explícita.'
        llamada = [{'name': herramienta, 'args': argumentos, 'id': f'ep2-{len(messages)}'}] if herramienta else []
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content=texto, tool_calls=llamada))])


def ejecutar_escenario(tipo):
    with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as carpeta:
        servicio = Reservas(Path(carpeta) / 'escenario.sqlite')
        inicio = (datetime.now(ZONA) + timedelta(days=3)).strftime('%Y-%m-%d') + ' 19:00'
        if tipo != 'datos_insuficientes':
            servicio.guardar('alumno', {'fecha': inicio[:10], 'hora': '19:00', 'cancha': 1, 'duracion': 60})
        if tipo == 'ocupado':
            propuesta = servicio.proponer('otro', 1, inicio)
            servicio.confirmar('otro', propuesta['token'])
        agente = construir('alumno', servicio, None, modelo=ModeloEscenario(inicio=inicio))
        if tipo == 'fallo_herramienta':
            with patch.object(servicio, 'consultar', side_effect=ConnectionError('fallo simulado privado')):
                resultado = agente.invoke({'messages': [('user', 'Quiero reservar una cancha')]}, {'recursion_limit': 24})
        else:
            resultado = agente.invoke({'messages': [('user', 'Quiero reservar una cancha')]}, {'recursion_limit': 24})
        herramientas = [{'herramienta': m.name, 'resultado': json.loads(m.content),
                         'estado': m.status} for m in resultado['messages'] if isinstance(m, ToolMessage)]
        confirmada = False
        if tipo == 'libre':
            # Acción explícita de la aplicación tras la respuesta del agente.
            propuesta = servicio.recordar('alumno')['propuesta']
            confirmada = servicio.confirmar('alumno', propuesta['token']).get('estado') == 'activa'
        acciones = [h['herramienta'] for h in herramientas]
        esperado = {
            'libre': acciones == ['planificar', 'disponibilidad', 'proponer'] and confirmada,
            'ocupado': acciones == ['planificar', 'disponibilidad', 'alternativas'] and not servicio.listar('alumno'),
            'datos_insuficientes': acciones == ['planificar'] and not servicio.listar('alumno'),
            'fallo_herramienta': acciones == ['planificar', 'disponibilidad'] and herramientas[-1]['estado'] == 'error' and not servicio.listar('alumno'),
        }[tipo]
        return {'escenario': tipo, 'modelo': 'doble determinista, no LLM', 'correcto': esperado,
                'herramientas': herramientas, 'respuesta': resultado['messages'][-1].content,
                'reservas_alumno': len(servicio.listar('alumno'))}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--salida', type=Path)
    args = parser.parse_args()
    evidencia = {'fecha_chile': datetime.now(ZONA).isoformat(),
                 'alcance': 'LangChain, herramientas y SQLite reales; modelo determinista de prueba.',
                 'escenarios': [ejecutar_escenario(t) for t in ('libre', 'ocupado', 'datos_insuficientes', 'fallo_herramienta')]}
    contenido = json.dumps(evidencia, ensure_ascii=False, indent=2)
    if args.salida:
        args.salida.parent.mkdir(parents=True, exist_ok=True)
        args.salida.write_text(contenido + '\n', encoding='utf-8')
    print(contenido)
    if not all(r['correcto'] for r in evidencia['escenarios']):
        raise SystemExit(1)


if __name__ == '__main__':
    main()

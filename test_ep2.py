"""Pruebas de memoria entre sesiones, planificación y grafo de herramientas."""
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langgraph.checkpoint.sqlite import SqliteSaver
from agente import construir
from escenarios_ep2 import ejecutar_escenario
from memoria_semantica import guardar_experiencia, recuperar_experiencias, MAX_RECUERDOS
from planificacion import crear_plan
from reservas import Reservas


class ModeloGuion(GenericFakeChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


def llamada(nombre, argumentos, identificador='prueba'):
    return AIMessage(content='', tool_calls=[{'name': nombre, 'args': argumentos, 'id': identificador}])


class PruebasEP2(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=Path(__file__).parent)
        self.archivo = Path(self.tmp.name) / 'ep2.sqlite'
        self.s = Reservas(self.archivo)

    def tearDown(self):
        self.tmp.cleanup()

    def test_similitud_sinonimos_entre_sesiones_y_aislamiento(self):
        guardar_experiencia(self.s, 'ana', 'Cancelar reserva en cancha Norte')
        guardar_experiencia(self.s, 'ana', 'Prefiero tarifa económica para mi equipo')
        nueva_sesion = Reservas(self.archivo)
        resultado = recuperar_experiencias(nueva_sesion, 'ana', 'Anular cita en campo Norte')
        self.assertEqual(resultado[0]['texto'], 'Cancelar reserva en cancha Norte')
        self.assertGreater(resultado[0]['similitud'], 0.9)
        self.assertEqual(recuperar_experiencias(nueva_sesion, 'otro', 'Anular cita'), [])
        self.assertEqual(recuperar_experiencias(nueva_sesion, 'ana', 'astronomía'), [])

    def test_memoria_acotada_y_sin_perder_contexto(self):
        self.s.guardar('ana', {'hora': '19:00', 'propuesta': {'token': 'ejemplo'}})
        for i in range(MAX_RECUERDOS + 1):
            guardar_experiencia(self.s, 'ana', f'Prefiero cancha Norte, experiencia {i}')
        contexto = self.s.recordar('ana')
        self.assertEqual(len(contexto['recuerdos_semanticos']), MAX_RECUERDOS)
        self.assertEqual(contexto['hora'], '19:00')
        self.assertEqual(contexto['propuesta']['token'], 'ejemplo')

    def test_recuperacion_integrada_al_agente(self):
        guardar_experiencia(self.s, 'ana', 'Prefiero cancelar reservas en cancha Norte')
        modelo = ModeloGuion(messages=iter([
            llamada('experiencias', {'consulta': 'anular cita en campo norte'}),
            AIMessage(content='Recuperé tu preferencia. ¿Quieres reutilizarla?')]))
        agente = construir('ana', Reservas(self.archivo), None, modelo=modelo)
        resultado = agente.invoke({'messages': [('user', 'Recuerda mi preferencia')]})
        observacion = next(m for m in resultado['messages'] if isinstance(m, ToolMessage))
        self.assertIn('Prefiero cancelar', observacion.content)

    def test_checkpoint_real_tras_reabrir_conexion(self):
        archivo = str(Path(self.tmp.name) / 'checkpoint.sqlite')
        config = {'configurable': {'thread_id': 'ana'}}
        with closing(sqlite3.connect(archivo, check_same_thread=False)) as conexion:
            modelo = ModeloGuion(messages=iter([AIMessage(content='Anotado: cancha Norte')]))
            construir('ana', self.s, SqliteSaver(conexion), modelo=modelo).invoke(
                {'messages': [('user', 'Prefiero cancha Norte')]}, config)
        with closing(sqlite3.connect(archivo, check_same_thread=False)) as conexion:
            modelo = ModeloGuion(messages=iter([AIMessage(content='Continuamos')]))
            respuesta = construir('ana', self.s, SqliteSaver(conexion), modelo=modelo).invoke(
                {'messages': [('user', 'Continuar')]}, config)
        self.assertTrue(any(m.content == 'Prefiero cancha Norte' for m in respuesta['messages']))

    def test_escenarios_grafo_real(self):
        for tipo in ('libre', 'ocupado', 'datos_insuficientes', 'fallo_herramienta'):
            with self.subTest(tipo=tipo):
                self.assertTrue(ejecutar_escenario(tipo)['correcto'])

    def test_plan_prioriza_validacion_y_limite(self):
        self.assertEqual(crear_plan('reservar', {})['estado'], 'datos_incompletos')
        self.assertEqual(crear_plan('reservar', {}, {'error': 'fallo', 'tipo': 'validacion'})['estado'], 'pedir_correccion')
        self.assertEqual(crear_plan('reservar', {}, {'error': 'fallo'}, 2)['estado'], 'detenido')
        completo = {'fecha': '2099-01-01', 'hora': '19:00', 'cancha': 1, 'duracion': 60}
        self.assertEqual(crear_plan('reservar', completo, {'disponible': False})['estado'], 'conflicto')
        self.assertEqual(crear_plan('reservar', completo, {'error': 'Horario ocupado', 'alternativas': []})['estado'], 'conflicto')

    def test_presupuesto_tecnico_de_herramientas(self):
        modelo = ModeloGuion(messages=iter([
            llamada('disponibilidad', {'cancha': 1, 'inicio': '2099-01-01 19:00'}, str(i))
            for i in range(14)]))
        agente = construir('ana', self.s, None, modelo=modelo)
        with patch.object(self.s, 'consultar', return_value={'disponible': True}) as consultar:
            agente.invoke({'messages': [('user', 'Consulta disponibilidad')]}, {'recursion_limit': 40})
            self.assertEqual(consultar.call_count, 12)


if __name__ == '__main__':
    unittest.main()

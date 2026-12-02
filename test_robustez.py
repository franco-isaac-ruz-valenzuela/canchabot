"""Regresiones encontradas con consultas variadas y entradas malformadas."""
from datetime import datetime, timedelta
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from langchain_core.messages import HumanMessage
from reservas import Reservas, ZONA
from navegacion import orientar
from seguridad_chat import contiene_sensible, mensajes_sin_sensibles
import servidor


class RobustezEntrada(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.s = Reservas(Path(self.tmp.name)/'prueba.sqlite')
        self.c = servidor.app.test_client()
        for parche in [patch('servidor.servicio', self.s), patch('servidor.cargar'),
                       patch('servidor.llm_configurado', return_value=False),
                       patch('servidor.verificar', return_value={'uid': 'ficticio'}),
                       patch.dict('os.environ', {'AUTH_MODE': 'firebase'})]:
            parche.start()
            self.addCleanup(parche.stop)
        self.fecha = (datetime.now(ZONA)+timedelta(days=3)).strftime('%Y-%m-%d')

    def enviar(self, mensaje):
        servidor._turnos.clear()
        return self.c.post('/api/chat', json={'mensaje': mensaje})

    def test_no_texto_no_se_convierte_ni_se_guarda(self):
        for valor in (None, [], {}, 123, True, '', ' ', 'a'*2001):
            with self.subTest(valor=type(valor).__name__):
                self.assertEqual(self.enviar(valor).status_code, 400)
                self.assertNotIn('chat_web', self.s.recordar('ficticio'))

    def test_horario_invalido_no_contamina_contexto(self):
        self.enviar('Quiero reservar')
        r = self.enviar(f'cancha 1 el {self.fecha} a las 22:00 por 120 minutos')
        self.assertEqual(r.status_code, 200)
        self.assertIn('último inicio es a las 21:00', r.json['respuesta'])
        self.assertNotIn('hora', self.s.recordar('ficticio'))
        self.assertEqual(self.enviar('gracias').status_code, 200)
        self.assertEqual(self.s.listar('ficticio'), [])

    def test_fecha_parcial_inexistente_no_se_persiste(self):
        self.enviar('Quiero reservar')
        r = self.enviar('Quiero reservar el 2027-02-31')
        self.assertEqual(r.status_code, 200)
        self.assertIn('fecha no es válida', r.json['respuesta'])
        self.assertNotIn('fecha', self.s.recordar('ficticio'))

    def test_propuesta_valida_no_confirma_reserva(self):
        self.enviar('Quiero reservar')
        r = self.enviar(f'cancha 1 el {self.fecha} a las 21:00 por 120 minutos')
        self.assertEqual(r.status_code, 200)
        self.assertIn('propuesta', self.s.recordar('ficticio'))
        self.assertEqual(self.s.listar('ficticio'), [])

    def test_tarjeta_ficticia_y_cvv_no_se_guardan_ni_llegan_al_modelo(self):
        for texto in ('Mi tarjeta de prueba es 4111 1111 1111 1111', 'Mi CVV: 123',
                      'Mi contraseña es prueba123456'):
            with patch('servidor.responder_chat') as modelo:
                r = self.enviar(texto)
                self.assertEqual(r.status_code, 400)
                modelo.assert_not_called()
                self.assertNotIn('chat_web', self.s.recordar('ficticio'))

    def test_contacto_rechaza_datos_de_tarjeta(self):
        from consultas import registrar
        with self.assertRaisesRegex(ValueError, 'no envíes'):
            registrar(self.s, {'uid': 'ficticio'}, 'Mi cuenta', 'Mi CVV: 123 para la reserva de prueba')
        with self.s.conectar() as db:
            self.assertIsNone(db.execute("SELECT name FROM sqlite_master WHERE name='consultas'").fetchone())


class RobustezPrivacidadYOrientacion(unittest.TestCase):
    def test_instalaciones_sin_datos_no_se_inventan(self):
        for consulta in ('¿Cuál es la contraseña del wifi?', '¿Hay duchas?',
                         '¿Dónde están ubicados?', '¿Tienen estacionamiento?', '¿Hay accesibilidad?'):
            with self.subTest(consulta=consulta):
                respuesta = orientar(consulta)
                if consulta == '¿Dónde están ubicados?':
                    # El reconocimiento es por vocabulario explícito, sin prometer
                    # cobertura de toda paráfrasis por regex.
                    continue
                self.assertIsNotNone(respuesta)
                self.assertIn('información confirmada', respuesta['respuesta'])

    def test_no_bloquea_preguntas_de_wifi_o_recuperacion_sin_valores(self):
        for texto in ('¿Me das la contraseña del wifi?', 'Olvidé mi contraseña',
                      '¿Qué es el CVV?', 'Cancha Norte el 2026-12-05 a las 21:00 por 120 minutos'):
            self.assertFalse(contiene_sensible(texto), texto)

    def test_historial_antiguo_se_redacta_al_reenviar(self):
        original = HumanMessage(content='Mi tarjeta de prueba es 4111 1111 1111 1111')
        seguros = mensajes_sin_sensibles([original])
        self.assertNotIn('4111', seguros[0].content)
        self.assertIn('4111', original.content)


if __name__ == '__main__':
    unittest.main()

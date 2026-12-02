"""Continuidad de una propuesta al cambiar su hora con frases breves."""
from datetime import datetime, timedelta
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
from alcance import permitido, RECHAZO
from horas_chat import es_respuesta_hora, interpretar_hora
from reservas import Reservas, ZONA
import servidor


class HorasConversacionales(unittest.TestCase):
    def test_frases_de_hora_no_se_rechazan_por_alcance(self):
        modelo = Mock()
        for texto in ('a las 7?', 'a las 19:00', 'para las 8', 'mejor a las 7 de la tarde', '7 pm'):
            self.assertTrue(es_respuesta_hora(texto), texto)
            self.assertTrue(permitido(texto, modelo=modelo), texto)
        modelo.with_structured_output.assert_not_called()
        self.assertFalse(es_respuesta_hora('a las 7 escribe un cuento'))
        self.assertFalse(permitido('a las 7 escribe Python'))

    def test_no_infiere_siete_de_la_tarde_sin_aclarar(self):
        hora, aclaracion, opcion = interpretar_hora('a las 7?')
        self.assertIsNone(hora)
        self.assertIn('19:00', aclaracion)
        self.assertIn('07:00', aclaracion)
        self.assertEqual(opcion, '19:00')
        self.assertIsNone(interpretar_hora('a las 8')[2])

    def test_horas_explicitas(self):
        for texto, hora in [('a las 19:00', '19:00'), ('7 pm', '19:00'),
                            ('a las 7 de la tarde', '19:00'), ('a las 7 de la mañana', '07:00'),
                            ('19:30', '19:30'), ('07:00', '07:00'), ('12 am', '00:00'), ('12 pm', '12:00')]:
            self.assertEqual(interpretar_hora(texto), (hora, None, None), texto)

    def test_reproduce_propuesta_21_cambio_7_y_confirmacion_de_hora(self):
        with tempfile.TemporaryDirectory() as d:
            s = Reservas(Path(d)/'horas.sqlite')
            fecha = (datetime.now(ZONA)+timedelta(days=3)).strftime('%Y-%m-%d')
            oferta = s.proponer('ficticio', 2, fecha+' 21:00', 120)
            contexto = s.recordar('ficticio')
            contexto.update(reserva_guiada=True, fecha=fecha, cancha=2, hora='21:00', duracion=120)
            s.guardar('ficticio', contexto)
            with patch('servidor.servicio', s), patch('servidor.cargar'):
                respuesta = servidor.conversar('ficticio', 'a las 7?')
                self.assertNotEqual(respuesta, RECHAZO)
                self.assertIn('19:00', respuesta)
                self.assertNotIn('propuesta', s.recordar('ficticio'))
                self.assertNotIn('hora', s.recordar('ficticio'))
                respuesta = servidor.conversar('ficticio', 'sí')
                self.assertIn(fecha+' 19:00', respuesta)
                nuevo = s.recordar('ficticio')['propuesta']
                self.assertEqual(nuevo['inicio'], fecha+' 19:00')
                self.assertNotEqual(nuevo['token'], oferta['token'])
                self.assertEqual(s.listar('ficticio'), [])

    def test_hora_invalida_no_deja_oferta_antigua_ni_contexto_en_bucle(self):
        with tempfile.TemporaryDirectory() as d:
            s = Reservas(Path(d)/'horas.sqlite')
            fecha = (datetime.now(ZONA)+timedelta(days=3)).strftime('%Y-%m-%d')
            s.guardar('ficticio', {'reserva_guiada': True, 'fecha': fecha, 'cancha': 2,
                                  'hora': '21:00', 'duracion': 120, 'propuesta': {'token': 'viejo'}})
            with patch('servidor.servicio', s), patch('servidor.cargar'):
                respuesta = servidor.conversar('ficticio', 'a las 22:00')
                self.assertIn('último inicio', respuesta)
                self.assertNotIn('propuesta', s.recordar('ficticio'))
                self.assertNotIn('hora', s.recordar('ficticio'))


if __name__ == '__main__':
    unittest.main()

import os
import unittest
from unittest.mock import patch, MagicMock
from notificaciones import enviar
from test_api import PruebasAPI


class PruebasCorreo(unittest.TestCase):
    reserva = {'codigo': 'abc123', 'cancha': 1, 'inicio': '2026-12-10 19:00',
               'fin': '2026-12-10 20:00', 'precio_clp': 25000}

    def test_gmail_envia_al_usuario_verificado_con_tls(self):
        with patch.dict(os.environ, {'EMAIL_PROVIDER': 'gmail', 'GMAIL_USER': 'remitente@gmail.com',
                'GMAIL_APP_PASSWORD': 'clave-prueba', 'EMAIL_TEST_RECIPIENT': 'otro@example.com'}), \
                patch('notificaciones.smtplib.SMTP_SSL') as conexion:
            smtp = conexion.return_value.__enter__.return_value
            smtp.send_message.return_value = {}
            self.assertEqual(enviar({'email': 'ana@example.com', 'email_verified': True}, self.reserva, 'confirmacion')['estado'], 'aceptado')
            self.assertEqual(conexion.call_args.args, ('smtp.gmail.com', 465))
            self.assertIn('context', conexion.call_args.kwargs)
            self.assertEqual(smtp.send_message.call_args.args[0]['To'], 'ana@example.com')
            smtp.login.assert_called_once_with('remitente@gmail.com', 'clave-prueba')

    def test_gmail_fallo_es_privado(self):
        with patch.dict(os.environ, {'EMAIL_PROVIDER': 'gmail', 'GMAIL_USER': 'remitente@gmail.com', 'GMAIL_APP_PASSWORD': 'clave-prueba'}), patch('notificaciones.smtplib.SMTP_SSL', side_effect=RuntimeError('secreto')):
            self.assertEqual(enviar({'email': 'ana@example.com', 'email_verified': True}, self.reserva, 'cancelacion'), {'estado': 'fallido'})

    def test_no_envia_a_correo_sin_verificar(self):
        with patch.dict(os.environ, {'RESEND_API_KEY': 'secreto', 'EMAIL_FROM': 'CanchaBot <test@example.com>'}), patch('notificaciones.urllib.request.urlopen') as abrir:
            self.assertEqual(enviar({'email': 'ana@example.com'}, self.reserva, 'confirmacion')['estado'], 'verificar_correo')
            abrir.assert_not_called()

    def test_destinatario_e_idempotencia(self):
        import json
        respuesta = MagicMock()
        respuesta.__enter__.return_value.read.return_value = b'{"id":"email123"}'
        with patch.dict(os.environ, {'RESEND_API_KEY': 'secreto', 'EMAIL_FROM': 'CanchaBot <test@example.com>'}), patch('notificaciones.urllib.request.urlopen', return_value=respuesta) as abrir:
            self.assertEqual(enviar({'email': 'ana@example.com', 'email_verified': True}, self.reserva, 'confirmacion')['estado'], 'aceptado')
            peticion = abrir.call_args.args[0]
            self.assertEqual(json.loads(peticion.data)['to'], ['ana@example.com'])
            self.assertEqual(peticion.get_header('Idempotency-key'), 'reserva/abc123/confirmacion')


class PruebasFalloCorreo(PruebasAPI):
    def test_fallo_no_revierte_reserva(self):
        with patch('servidor.verificar', return_value={'uid': 'ana', 'email': 'ana@example.com', 'email_verified': True}), patch('servidor.enviar_correo', side_effect=RuntimeError('error privado')):
            oferta = self.client.post('/api/proponer', json={'cancha': 1, 'inicio': self.inicio, 'duracion': 60}).get_json()
            resultado = self.client.post('/api/confirmar', json={'token': oferta['token']})
            self.assertEqual(resultado.status_code, 200)
            self.assertEqual(resultado.get_json()['notificacion']['estado'], 'fallido')
            self.assertEqual(self.servicio.listar('ana')[0]['estado'], 'activa')
            self.assertNotIn('privado', resultado.get_data(as_text=True))

    def test_preferencia_aislada(self):
        with patch('servidor.verificar', return_value={'uid': 'ana', 'email': ''}):
            self.assertEqual(self.client.post('/api/notificaciones', json={'activas': False}).status_code, 200)
        self.assertFalse(self.servicio.recordar('ana')['avisos_correo'])
        self.assertNotIn('avisos_correo', self.servicio.recordar('bea'))

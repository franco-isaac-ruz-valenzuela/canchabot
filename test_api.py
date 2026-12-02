import os
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch
from autenticacion import verificar, SesionInvalida
from reservas import Reservas, ZONA
import servidor


class PruebasIdentidad(unittest.TestCase):
    def test_rechaza_sin_token(self):
        with self.assertRaises(SesionInvalida):
            verificar(None)

    def test_rechaza_token_falso(self):
        with patch('autenticacion.verify_firebase_token', side_effect=ValueError('firma inválida')):
            with self.assertRaises(SesionInvalida):
                verificar('Bearer falso')

    def test_proyecto_y_emisor(self):
        with patch.dict(os.environ, {'FIREBASE_PROJECT_ID': 'proyecto-prueba'}):
            with patch('autenticacion.verify_firebase_token', return_value={
                    'sub': 'ana', 'iss': 'https://securetoken.google.com/otro'}) as validar:
                with self.assertRaises(SesionInvalida):
                    verificar('Bearer token')
                self.assertEqual(validar.call_args.kwargs['audience'], 'proyecto-prueba')


class PruebasAPI(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=Path(__file__).parent)
        self.servicio = Reservas(Path(self.tmp.name) / 'test.sqlite')
        self.patches = [patch('servidor.servicio', self.servicio), patch('servidor.cargar'),
                        patch.dict(os.environ, {'AUTH_MODE': 'firebase'})]
        for p in self.patches:
            p.start()
        self.client = servidor.app.test_client()
        self.inicio = (datetime.now(ZONA) + timedelta(days=2)).strftime('%Y-%m-%d') + ' 19:00'

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()
        self.tmp.cleanup()

    def test_verificacion_firebase_controla_acceso(self):
        usuario = {'uid': 'ana', 'email': 'ana@example.com', 'email_verified': False}
        with patch('servidor.verificar', return_value=usuario):
            self.assertEqual(self.client.get('/api/estado').status_code, 403)
            self.assertFalse(self.client.get('/api/verificacion').json['verificado'])
            self.assertEqual(self.client.post('/api/verificacion-confirmar', json={'codigo': '123456'}).status_code, 403)
        with patch('servidor.verificar', return_value={**usuario, 'email_verified': True}):
            self.assertEqual(self.client.get('/api/estado').status_code, 200)
            self.assertTrue(self.client.get('/api/verificacion').json['verificado'])
            self.assertEqual(self.client.post('/api/verificacion-enviar', json={}).status_code, 410)

    def test_operaciones_requieren_login(self):
        self.assertEqual(self.client.get('/api/estado').status_code, 401)
        for accion in ('proponer', 'confirmar', 'cancelar', 'chat'):
            self.assertEqual(self.client.post('/api/' + accion, json={}).status_code, 401)

    def test_config_no_expone_secreto(self):
        with patch.dict(os.environ, {'OPENAI_API_KEY': 'secreto-no-publico',
                                    'GROQ_API_KEY': 'groq-no-publico',
                                    'FIREBASE_SERVICE_ACCOUNT_JSON': 'credencial-no-publica'}):
            respuesta = self.client.get('/api/config')
            self.assertNotIn('secreto-no-publico', respuesta.get_data(as_text=True))
            self.assertNotIn('groq-no-publico', respuesta.get_data(as_text=True))
            self.assertNotIn('credencial-no-publica', respuesta.get_data(as_text=True))

    def test_cuota_ia_sin_filtrar_detalles(self):
        error = RuntimeError('detalle confidencial del proveedor')
        error.status_code = 429
        error.body = {'code': 'rate_limit_exceeded'}
        with patch('servidor.verificar', return_value={'uid': 'ana', 'email': ''}), \
                patch('servidor.conversar', side_effect=error):
            respuesta = self.client.post('/api/chat', json={'mensaje': 'hola'})
            self.assertEqual(respuesta.status_code, 200)
            self.assertIn('Modo guiado', respuesta.get_json()['respuesta'])
            self.assertNotIn('confidencial', respuesta.get_data(as_text=True))

    def test_guiado_prepara_propuesta_sin_confirmar_ni_reintentar_ia(self):
        error = RuntimeError('cuota')
        error.status_code = 429
        uid = 'guiado_' + Path(self.tmp.name).name
        with patch('servidor.verificar', return_value={'uid': uid, 'email': ''}), patch('servidor.conversar', side_effect=error) as modelo:
            primero = self.client.post('/api/chat', json={'mensaje': 'hola'})
            self.assertEqual(primero.status_code, 200)
            segundo = self.client.post('/api/chat', json={'mensaje': 'Cancha Norte ' + self.inicio + ' por 1 hora'})
            self.assertEqual(segundo.status_code, 200)
            self.assertIn('Webpay', segundo.json['respuesta'])
            self.assertEqual(modelo.call_count, 1)
            self.assertTrue(self.servicio.recordar(uid).get('propuesta'))
            self.assertEqual(self.servicio.listar(uid), [])
            self.assertEqual(segundo.json['acciones'][0]['destino'], 'propuesta')

    def test_ayudame_a_reservar_completa_pasos_sin_llm(self):
        with patch('servidor.llm_configurado', side_effect=AssertionError('No debe depender de IA')):
            respuesta = servidor.conversar('pasos', 'ayudame a reservar')
            self.assertIn('Elige una cancha', respuesta)
            self.assertIn('me falta', servidor.conversar('pasos', 'Quiero consultar la cancha 1.'))
            self.assertIn('me falta', servidor.conversar('pasos', 'Quiero una duración de 60 minutos.'))
            final = servidor.conversar('pasos', 'Quiero jugar el ' + self.inicio)
            self.assertIn('Webpay', final)
            self.assertTrue(self.servicio.recordar('pasos').get('propuesta'))
            self.assertEqual(self.servicio.listar('pasos'), [])

    def test_origen_vercel_exacto(self):
        with patch('servidor.verificar', return_value={'uid': 'ana', 'email': ''}), \
                patch.dict(os.environ, {'VERCEL_URL': 'canchabot-prueba.vercel.app'}):
            datos = {'cancha': 1, 'inicio': self.inicio, 'duracion': 60}
            self.assertEqual(self.client.post('/api/proponer', json=datos,
                headers={'Origin': 'https://canchabot-prueba.vercel.app'}).status_code, 200)
            self.assertEqual(self.client.post('/api/proponer', json=datos,
                headers={'Origin': 'https://otro.vercel.app'}).status_code, 403)

    def test_identidad_inyectada_y_aislamiento(self):
        with patch('servidor.verificar', return_value={'uid': 'ana', 'email': 'ana@example.org', 'email_verified': True}):
            propuesta = self.client.post('/api/proponer', json={
                'cliente': 'luis', 'cancha': 1, 'inicio': self.inicio, 'duracion': 60}).get_json()
            reserva = self.client.post('/api/confirmar', json={'token': propuesta['token'], 'cliente': 'luis'}).get_json()
            self.assertEqual(len(self.client.get('/api/estado').get_json()['reservas']), 1)
        with patch('servidor.verificar', return_value={'uid': 'luis', 'email': 'luis@example.org', 'email_verified': True}):
            self.assertEqual(self.client.get('/api/estado').get_json()['reservas'], [])
            respuesta = self.client.post('/api/cancelar', json={'codigo': reserva['codigo'], 'cliente': 'ana'}).get_json()
            self.assertFalse(respuesta['cancelada'])

    def test_origen_ajeno_no_puede_escribir(self):
        with patch('servidor.verificar', return_value={'uid': 'ana', 'email': ''}):
            r = self.client.post('/api/proponer', json={}, headers={'Origin': 'https://otro.example'})
            self.assertEqual(r.status_code, 403)


if __name__ == '__main__':
    unittest.main()

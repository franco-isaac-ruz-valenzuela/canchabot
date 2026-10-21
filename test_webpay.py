"""Pago sandbox: identidad, importe, retorno, idempotencia y fallos de red."""
import json
import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock, patch
from reservas import Reservas, ZONA
from webpay import PagosWebpay, RepositorioPagos, WebpayNoDisponible, ClienteWebpayPrueba, HOST, base_publica
import servidor


class BaseWebpay:
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=Path(__file__).parent)
        self.s = Reservas(Path(self.tmp.name) / 'pagos.sqlite')
        self.inicio = (datetime.now(ZONA) + timedelta(days=3)).strftime('%Y-%m-%d') + ' 19:00'
        propuesta = self.s.proponer('ana', 1, self.inicio)
        self.reserva = self.s.confirmar('ana', propuesta['token'])
        self.codigo = self.reserva['codigo']
        self.cliente = MagicMock()
        self.cliente.crear.return_value = {'token': 'a'*64, 'url': HOST + '/webpayserver/initTransaction'}
        self.pagos = PagosWebpay(self.s, self.cliente)
        self.env = patch.dict(os.environ, {'WEBPAY_TEST_ENABLED': 'true', 'PUBLIC_BASE_URL': 'https://cancha.example'})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def respuesta(self, estado='AUTHORIZED', codigo=0, **cambios):
        registro = self.pagos.repo.obtener(self.codigo)
        return {'amount': registro['monto'], 'buy_order': registro['orden'],
                'session_id': registro['sesion'], 'status': estado, 'response_code': codigo, **cambios}

class PruebasWebpay(BaseWebpay, unittest.TestCase):
    def test_monto_de_base_y_aislamiento(self):
        with self.assertRaises(ValueError):
            self.pagos.crear('otro', self.codigo)
        self.cliente.crear.assert_not_called()
        resultado = self.pagos.crear('ana', self.codigo)
        self.assertEqual(resultado['monto'], 25000)
        self.assertEqual(self.cliente.crear.call_args.args[2:], (25000, 'https://cancha.example/api/webpay/retorno'))
        self.assertEqual(RepositorioPagos(self.s).listar_publicos('otro'), {})
        self.assertNotIn('token', json.dumps(RepositorioPagos(self.s).listar_publicos('ana')))

    def test_aprobacion_y_retorno_repetido_tras_reinicio(self):
        self.pagos.crear('ana', self.codigo)
        self.cliente.confirmar.return_value = self.respuesta()
        self.assertEqual(self.pagos.resolver('a'*64)['estado'], 'pagado_prueba')
        reinicio = PagosWebpay(Reservas(self.s.archivo), self.cliente)
        self.assertEqual(reinicio.resolver('a'*64)['estado'], 'pagado_prueba')
        self.cliente.confirmar.assert_called_once()
        with self.assertRaises(ValueError):
            reinicio.crear('ana', self.codigo)
        self.cliente.crear.assert_called_once()

    def test_rechazo_permite_otro_intento(self):
        self.pagos.crear('ana', self.codigo)
        self.cliente.confirmar.return_value = self.respuesta('FAILED', -1)
        self.assertEqual(self.pagos.resolver('a'*64)['estado'], 'rechazado')
        self.cliente.crear.return_value['token'] = 'b'*64
        self.assertEqual(self.pagos.crear('ana', self.codigo)['token'], 'b'*64)

    def test_importe_orden_y_sesion_alterados_no_acreditan(self):
        self.pagos.crear('ana', self.codigo)
        for cambio in ({'amount': 1}, {'buy_order': 'falsa'}, {'session_id': 'otro'}):
            with self.subTest(cambio=cambio):
                self.cliente.confirmar.return_value = self.respuesta(**cambio)
                with self.assertRaises(WebpayNoDisponible):
                    self.pagos.resolver('a'*64)
                self.assertEqual(self.pagos.repo.obtener(self.codigo)['estado'], 'verificando')

    def test_timeout_tras_aprobacion_reconcilia_sin_repetir_pago(self):
        self.pagos.crear('ana', self.codigo)
        self.cliente.confirmar.side_effect = WebpayNoDisponible('timeout')
        self.cliente.estado.return_value = self.respuesta()
        self.assertEqual(self.pagos.resolver('a'*64)['estado'], 'pagado_prueba')
        self.cliente.crear.assert_called_once()

    def test_error_red_conserva_verificacion_y_bloquea_otro_pago(self):
        self.pagos.crear('ana', self.codigo)
        self.cliente.confirmar.side_effect = WebpayNoDisponible('timeout')
        self.cliente.estado.side_effect = WebpayNoDisponible('timeout')
        with self.assertRaises(WebpayNoDisponible):
            self.pagos.resolver('a'*64)
        with self.assertRaises(WebpayNoDisponible):
            self.pagos.crear('ana', self.codigo)
        self.cliente.crear.assert_called_once()
        self.assertEqual(self.pagos.repo.obtener(self.codigo)['estado'], 'verificando')

    def test_abandono_consulta_sin_confirmar_y_reutiliza_intento(self):
        self.pagos.crear('ana', self.codigo)
        self.cliente.estado.return_value = self.respuesta('INITIALIZED', None)
        self.assertEqual(self.pagos.resolver('a'*64, confirmar=False)['estado'], 'pendiente')
        self.assertEqual(self.pagos.crear('ana', self.codigo)['token'], 'a'*64)
        self.cliente.confirmar.assert_not_called()
        self.cliente.crear.assert_called_once()

    def test_token_ajeno_y_url_de_produccion_rechazados(self):
        with self.assertRaises(ValueError):
            self.pagos.resolver('f'*64)
        self.cliente.confirmar.assert_not_called()
        self.cliente.crear.return_value['url'] = 'https://webpay3g.transbank.cl/webpayserver/initTransaction'
        with self.assertRaises(WebpayNoDisponible):
            self.pagos.crear('ana', self.codigo)

    def test_pagos_desactivados_y_reserva_cancelada(self):
        with patch.dict(os.environ, {'WEBPAY_TEST_ENABLED': 'false'}):
            with self.assertRaises(ValueError):
                self.pagos.crear('ana', self.codigo)
        self.s.cancelar('ana', self.codigo)
        with self.assertRaises(ValueError):
            self.pagos.crear('ana', self.codigo)
        self.cliente.crear.assert_not_called()

    def test_dos_solicitudes_concurrentes_no_crean_dos_transacciones(self):
        def crear():
            try:
                return PagosWebpay(self.s, self.cliente).crear('ana', self.codigo)
            except ValueError:
                return None
        # El segundo turno puede leer el token ya creado y consultar su estado.
        self.cliente.estado.side_effect = lambda token: self.respuesta('INITIALIZED', None)
        with ThreadPoolExecutor(max_workers=2) as pool:
            resultados = list(pool.map(lambda _: crear(), range(2)))
        self.assertTrue(any(r for r in resultados))
        self.cliente.crear.assert_called_once()

    def test_cliente_rest_solo_envia_al_sandbox(self):
        respuesta = MagicMock()
        respuesta.__enter__.return_value.read.return_value = b'{"token":"prueba"}'
        with patch('webpay.urlopen', return_value=respuesta) as enviar:
            ClienteWebpayPrueba().crear('orden', 'sesion', 25000, 'https://cancha.example/api/webpay/retorno')
        peticion = enviar.call_args.args[0]
        self.assertTrue(peticion.full_url.startswith(HOST + '/'))
        self.assertEqual(json.loads(peticion.data)['amount'], 25000)
        with patch.dict(os.environ, {'PUBLIC_BASE_URL': 'http://sitio-inseguro.example'}):
            with self.assertRaises(ValueError):
                base_publica()


class PruebasAPIWebpay(BaseWebpay, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.patches = [patch('servidor.servicio', self.s), patch('servidor.cargar'),
                        patch('servidor.PagosWebpay', side_effect=lambda servicio: PagosWebpay(servicio, self.cliente)),
                        patch.dict(os.environ, {'AUTH_MODE': 'firebase'})]
        for p in self.patches:
            p.start()
        self.api = servidor.app.test_client()

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()
        super().tearDown()

    def test_creacion_requiere_login_y_no_confia_en_monto_cliente(self):
        self.assertEqual(self.api.post('/api/webpay-crear', json={'codigo': self.codigo}).status_code, 401)
        with patch('servidor.verificar', return_value={'uid': 'ana'}):
            respuesta = self.api.post('/api/webpay-crear', json={'codigo': self.codigo, 'monto': 1, 'cliente': 'otro'})
            self.assertEqual(respuesta.status_code, 200)
            self.assertEqual(respuesta.json['monto'], 25000)
            publico = self.api.get('/api/estado').json
            self.assertNotIn('token', json.dumps(publico['pagos']))

    def test_retorno_get_y_post_sin_firebase_y_sin_doble_confirmacion(self):
        self.pagos.crear('ana', self.codigo)
        self.cliente.confirmar.return_value = self.respuesta()
        with patch('servidor.verificar') as verificar:
            for metodo in ('get', 'post'):
                r = (self.api.get('/api/webpay/retorno?token_ws='+'a'*64) if metodo == 'get' else
                     self.api.post('/api/webpay/retorno', data={'token_ws': 'a'*64}))
                self.assertEqual(r.status_code, 303)
                self.assertEqual(r.location, '/?webpay=retorno#reservas')
            verificar.assert_not_called()
        self.cliente.confirmar.assert_called_once()

    def test_abandono_y_token_inventado_no_confirman(self):
        self.pagos.crear('ana', self.codigo)
        self.cliente.estado.return_value = self.respuesta('INITIALIZED', None)
        r = self.api.post('/api/webpay/retorno', data={'TBK_TOKEN': 'a'*64})
        self.assertEqual(r.status_code, 303)
        self.cliente.confirmar.assert_not_called()
        r = self.api.get('/api/webpay/retorno?token_ws='+'b'*64+'&status=AUTHORIZED&amount=25000')
        self.assertIn('webpay=revisar', r.location)
        self.assertNotEqual(self.pagos.repo.obtener(self.codigo)['estado'], 'pagado_prueba')

    def test_otro_usuario_no_puede_revisar_pago_y_origen_ajeno_rechazado(self):
        self.pagos.crear('ana', self.codigo)
        with patch('servidor.verificar', return_value={'uid': 'otro'}):
            self.assertEqual(self.api.post('/api/webpay-estado', json={'codigo': self.codigo}).status_code, 400)
            self.assertEqual(self.api.post('/api/webpay-crear', json={'codigo': self.codigo},
                headers={'Origin': 'https://ajeno.example'}).status_code, 403)
        self.cliente.estado.assert_not_called()


if __name__ == '__main__':
    unittest.main()

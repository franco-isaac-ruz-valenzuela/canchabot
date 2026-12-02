"""Política, límites temporales y cargo verificado antes de cancelar."""
import unittest
from datetime import datetime, timedelta
from unittest.mock import patch
from test_webpay import BaseWebpay
from reservas import ZONA
import servidor


class Cancelaciones(BaseWebpay, unittest.TestCase):
    def reloj(self, horas):
        ahora = datetime.strptime(self.inicio, '%Y-%m-%d %H:%M').replace(tzinfo=ZONA) - timedelta(hours=horas)
        parche = patch('webpay.datetime', wraps=datetime)
        reloj = parche.start()
        reloj.now.return_value = ahora
        self.addCleanup(parche.stop)

    def test_limite_exacto_gratuito_y_aislamiento(self):
        self.reloj(4)
        self.assertEqual(self.pagos.cotizar_cancelacion('ana', self.codigo)['monto'], 0)
        with self.assertRaises(ValueError):
            self.pagos.cotizar_cancelacion('otro', self.codigo)
        self.assertTrue(self.pagos.cancelar('ana', self.codigo)['cancelada'])
        self.cliente.crear.assert_not_called()

    def test_cargo_no_se_puede_omitir_y_pago_cancela_una_vez(self):
        self.reloj(3.99)
        self.assertEqual(self.pagos.cotizar_cancelacion('ana', self.codigo)['monto'], 5000)
        with self.assertRaises(ValueError):
            self.pagos.cancelar('ana', self.codigo)
        self.assertEqual(self.pagos.crear('ana', self.codigo, 'cancelacion')['monto'], 5000)
        registro = self.pagos.repo.obtener('cancelacion_' + self.codigo)
        self.assertEqual(self.s.listar('ana')[0]['estado'], 'activa')
        self.cliente.confirmar.return_value = {'status': 'AUTHORIZED', 'response_code': 0,
            'amount': 5000, 'buy_order': registro['orden'], 'session_id': registro['sesion']}
        self.pagos.resolver('a'*64)
        self.pagos.resolver('a'*64)
        self.assertEqual(self.s.listar('ana')[0]['estado'], 'cancelada')
        self.cliente.confirmar.assert_called_once()
        self.assertIsNone(self.pagos.repo.obtener(self.codigo))

    def test_rechazado_o_abandonado_mantiene_reserva(self):
        self.reloj(2)
        self.pagos.crear('ana', self.codigo, 'cancelacion')
        r = self.pagos.repo.obtener('cancelacion_' + self.codigo)
        respuesta = {'status': 'INITIALIZED', 'amount': 5000, 'buy_order': r['orden'], 'session_id': r['sesion']}
        self.cliente.estado.return_value = respuesta
        self.pagos.resolver('a'*64, confirmar=False)
        self.cliente.confirmar.assert_not_called()
        self.cliente.confirmar.return_value = {**respuesta, 'status': 'FAILED', 'response_code': -1}
        self.pagos.resolver('a'*64)
        self.assertEqual(self.s.listar('ana')[0]['estado'], 'activa')

    def test_partido_iniciado_no_cancelable(self):
        self.reloj(0)
        with self.assertRaises(ValueError):
            self.pagos.cancelar('ana', self.codigo)

    def test_api_impide_saltar_cargo_y_ignora_monto_inyectado(self):
        self.reloj(2)
        with patch('servidor.servicio', self.s), patch('servidor.cargar'), patch('servidor.verificar', return_value={'uid':'ana'}), patch('servidor.PagosWebpay', return_value=self.pagos):
            api = servidor.app.test_client()
            self.assertEqual(api.post('/api/cancelar', json={'codigo':self.codigo, 'monto':0}).status_code, 400)
            self.assertEqual(api.post('/api/cancelacion-cotizar', json={'codigo':self.codigo}).json['monto'], 5000)
            r = api.post('/api/cancelacion-pagar', json={'codigo':self.codigo, 'monto':1})
            self.assertEqual(r.status_code, 200)
            self.assertEqual(r.json['monto'], 5000)


if __name__ == '__main__':
    unittest.main()

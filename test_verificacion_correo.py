import os
import unittest
from unittest.mock import patch
from verificacion_correo import huella, validar_codigo


class PruebasVerificacion(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {'EMAIL_OTP_SECRET': 'secreto-de-prueba'})
        self.env.start()
        self.usuario = {'uid': 'ana', 'email': 'ana@example.com'}
        self.datos = {'email': 'ana@example.com', 'vence': 1000, 'intentos': 0,
                      'nonce': 'nonce', 'hash': huella(self.usuario, '012345', 'nonce')}

    def tearDown(self):
        self.env.stop()

    def test_codigo_valido_con_cero_inicial_y_un_solo_uso(self):
        self.assertTrue(validar_codigo(self.datos, self.usuario, '012345', 100)[0])
        self.assertNotIn('hash', self.datos)
        self.assertFalse(validar_codigo(self.datos, self.usuario, '012345', 100)[0])

    def test_otro_usuario_no_puede_usarlo(self):
        otro = {'uid': 'luis', 'email': 'ana@example.com'}
        self.assertFalse(validar_codigo(self.datos, otro, '012345', 100)[0])

    def test_otro_correo_no_puede_usarlo(self):
        otro = {'uid': 'ana', 'email': 'otro@example.com'}
        self.assertFalse(validar_codigo(self.datos, otro, '012345', 100)[0])

    def test_vencido(self):
        self.assertFalse(validar_codigo(self.datos, self.usuario, '012345', 1000)[0])

    def test_cinco_intentos_bloquean_incluso_el_codigo_correcto(self):
        for _ in range(5):
            self.assertFalse(validar_codigo(self.datos, self.usuario, '999999', 100)[0])
        self.assertFalse(validar_codigo(self.datos, self.usuario, '012345', 100)[0])

    def test_codigo_anterior_invalido_tras_reenvio(self):
        self.datos.update(nonce='nuevo', hash=huella(self.usuario, '555555', 'nuevo'))
        self.assertFalse(validar_codigo(self.datos, self.usuario, '012345', 100)[0])
        self.assertTrue(validar_codigo(self.datos, self.usuario, '555555', 100)[0])

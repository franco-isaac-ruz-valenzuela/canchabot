import tempfile
import unittest
from pathlib import Path
from consultas import registrar
from reservas import Reservas


class ConsultasLocales(unittest.TestCase):
    def test_registro_privado_y_limite_por_usuario(self):
        with tempfile.TemporaryDirectory() as carpeta:
            s = Reservas(Path(carpeta) / 'consultas.sqlite')
            r = registrar(s, {'uid':'ana'}, 'Objetos olvidados', 'Mochila azul en cancha Norte')
            self.assertEqual(r['estado'], 'registrada')
            with self.assertRaises(ValueError):
                registrar(s, {'uid':'ana'}, 'Mi cuenta', 'Otro mensaje de prueba')
            otro = registrar(s, {'uid':'otro'}, 'Mi cuenta', 'Una consulta diferente')
            self.assertNotEqual(r['codigo'], otro['codigo'])
            with s.conectar() as db:
                self.assertEqual(db.execute('SELECT uid FROM consultas WHERE codigo=?', (r['codigo'],)).fetchone()['uid'], 'ana')

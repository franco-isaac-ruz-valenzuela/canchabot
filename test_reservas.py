import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path
from reservas import Reservas, ZONA


class PruebasReservas(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=Path(__file__).parent)
        self.archivo = Path(self.tmp.name) / 'prueba.sqlite'
        self.s = Reservas(self.archivo)
        self.dia = (datetime.now(ZONA) + timedelta(days=2)).strftime('%Y-%m-%d')
        self.inicio = self.dia + ' 19:00'

    def tearDown(self):
        self.tmp.cleanup()

    def test_memoria_tras_reinicio(self):
        self.s.guardar('ana', {'hora': '19:00'})
        self.assertEqual(Reservas(self.archivo).recordar('ana')['hora'], '19:00')
        self.assertEqual(self.s.recordar('otro'), {})

    def test_solapamiento_y_limite_contiguo(self):
        p = self.s.proponer('ana', 1, self.inicio, 90)
        self.s.confirmar('ana', p['token'])
        self.assertFalse(self.s.consultar(1, self.dia + ' 20:00')['disponible'])
        self.assertTrue(self.s.consultar(1, self.dia + ' 20:30')['disponible'])

    def test_cambio_de_condiciones_y_reintento(self):
        p = self.s.proponer('ana', 1, self.inicio)
        q = self.s.proponer('luis', 1, self.inicio)
        self.s.confirmar('luis', q['token'])
        self.assertIn('error', self.s.confirmar('ana', p['token']))
        self.assertTrue(self.s.alternativas(self.inicio))
        self.assertEqual(self.s.listar('ana'), [])

    def test_cancelacion_y_aislamiento(self):
        p = self.s.proponer('ana', 1, self.inicio)
        r = self.s.confirmar('ana', p['token'])
        self.assertFalse(self.s.cancelar('otro', r['codigo'])['cancelada'])
        self.assertTrue(self.s.cancelar('ana', r['codigo'])['cancelada'])
        self.assertTrue(self.s.consultar(1, self.inicio)['disponible'])

    def test_confirmacion_unica(self):
        self.assertIn('error', self.s.confirmar('ana', 'inventado'))
        p = self.s.proponer('ana', 1, self.inicio)
        self.s.confirmar('ana', p['token'])
        self.assertIn('error', self.s.confirmar('ana', p['token']))
        self.assertEqual(len(self.s.listar('ana')), 1)

    def test_concurrencia(self):
        a = self.s.proponer('ana', 1, self.inicio)
        b = self.s.proponer('luis', 1, self.inicio)
        with ThreadPoolExecutor(max_workers=2) as executor:
            resultados = list(executor.map(lambda par: Reservas(self.archivo).confirmar(*par),
                                          [('ana', a['token']), ('luis', b['token'])]))
        self.assertEqual(sum('codigo' in r for r in resultados), 1)

    def test_validacion(self):
        for cancha, inicio, duracion in [(6, self.inicio, 60), (1, '2000-01-01 19:00', 60),
                                        (1, self.dia + ' 22:30', 90), (1, self.inicio, 45)]:
            with self.assertRaises(ValueError):
                self.s.consultar(cancha, inicio, duracion)

    def test_cinco_canchas_reservan_sin_conflicto_entre_sectores(self):
        for cancha in range(1, 6):
            with self.subTest(cancha=cancha):
                oferta = self.s.proponer('ana', cancha, self.inicio, 60)
                reserva = self.s.confirmar('ana', oferta['token'])
                self.assertEqual(reserva['cancha'], cancha)
                self.assertFalse(self.s.consultar(cancha, self.inicio)['disponible'])
                self.assertFalse(self.s.cancelar('otro', reserva['codigo'])['cancelada'])
        self.assertEqual(len(self.s.listar('ana')), 5)


if __name__ == '__main__':
    unittest.main()

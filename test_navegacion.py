import unittest
from unittest.mock import patch
from navegacion import orientar, opciones_reserva
from alcance import permitido
import servidor


class NavegacionSitio(unittest.TestCase):
    def test_ofrece_opciones_sin_confirmar_ni_inventar_disponibilidad(self):
        acciones=opciones_reserva('quiero reservar','¿Prefieres Cancha Norte a las 22:00? ¿Quieres que la reserve?',{})
        self.assertEqual(acciones[0]['destino'],'consulta')
        self.assertIn('Consulta la disponibilidad',acciones[0]['mensaje'])
        self.assertNotIn('propuesta',[a['destino'] for a in acciones])
        listas=opciones_reserva('si','Tu cancha tiene una propuesta disponible',{'propuesta':{'token':'prueba'}})
        self.assertEqual(listas[0]['destino'],'propuesta')
        self.assertEqual(opciones_reserva('cancelar','Puedes cancelar tu reserva',{}),[])

    def test_secciones_sin_llm(self):
        casos={'das el link de contacto?':'contacto', 'dónde está ayuda':'ayuda',
               'ver mi cuenta':'cuenta', 'ver historial':'historial',
               'aviso legal':'aviso', 'términos y condiciones':'terminos',
               'política de envíos':'confirmaciones', 'pago seguro':'pagos',
               'cuánto cobran por cancelar':'cancelaciones', 'ver canchas':'canchas',
               'muéstrame mis reservas':'reservas', 'sobre nosotros':'inicio'}
        with patch('servidor.cargar'), patch('servidor.llm_configurado', side_effect=RuntimeError('sin IA')):
            for mensaje, destino in casos.items():
                with self.subTest(mensaje=mensaje):
                    info=orientar(mensaje)
                    self.assertEqual(info['acciones'][0]['destino'], destino)
                    self.assertTrue(permitido(mensaje))
                    self.assertEqual(servidor.conversar('prueba',mensaje),info['respuesta'])

    def test_reserva_con_datos_continua_hacia_agente(self):
        self.assertIsNone(orientar('Quiero reservar cancha 1 mañana a las 19:00 por 60 minutos'))
        self.assertIsNone(orientar('Cuéntame un cuento de dragones'))

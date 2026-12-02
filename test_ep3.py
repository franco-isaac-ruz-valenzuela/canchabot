"""Contratos de métricas, trazabilidad, privacidad e importación de la EP3."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from observabilidad import trazar, paso, leer_jsonl, metricas, validar_traza, resumen
from escenarios_ep3 import ejecutar
import servidor


def registro(evaluacion=None, error=False, tokens=None):
    with trazar('tipico', 'caso_1', 'prueba', persistir=False) as t:
        with paso('modelo', 'agente') as e:
            e['tokens'] = tokens
        if evaluacion is not None:
            t.evaluar({'regla': evaluacion})
        if error:
            t.datos['estado'] = 'error'
    return validar_traza(t.datos)


class PruebasMetricasEP3(unittest.TestCase):
    def test_denominadores_sin_evaluacion_y_sin_repeticiones(self):
        a, b, c = registro(True), registro(False), registro()
        m = metricas([a, b, c])
        self.assertEqual(m['precision_reglas_pct'], 50)
        self.assertEqual(m['consistencia_pct'], 50)
        self.assertEqual(m['evaluadas'], 2)
        self.assertIsNone(metricas([a])['consistencia_pct'])
        self.assertIsNone(metricas([])['precision_reglas_pct'])

    def test_tokens_desconocidos_no_equivalen_a_cero(self):
        a = registro(True, tokens={'entrada': 5, 'salida': 2, 'total': 7})
        b = registro(True)
        m = metricas([a, b])
        self.assertEqual(m['tokens_conocidos'], 7)
        self.assertEqual(m['cobertura_tokens_pct'], 50)
        self.assertIsNone(b['tokens'])

    def test_no_mezcla_modelos_para_consistencia_y_p95(self):
        a, b = registro(True), registro(False)
        b['modelo'] = 'otro'
        a['duracion_ms'], b['duracion_ms'] = 10, 100
        m = metricas([a, b])
        self.assertIsNone(m['consistencia_pct'])
        self.assertEqual(m['latencia_p95_ms'], 100)
        self.assertEqual(m['latencia_media_ms'], 55)

    def test_fallo_esperado_se_distingue_de_error_final(self):
        with tempfile.TemporaryDirectory() as d:
            r = ejecutar('fallo_herramienta', 'doble', Path(d)/'trazas.jsonl')
        r = validar_traza(r)
        self.assertTrue(all(r['evaluacion'].values()))
        self.assertEqual(r['estado'], 'ok')
        self.assertGreater(r['errores_eventos'], 0)
        self.assertEqual(metricas([r])['error_ejecucion_pct'], 0)
        self.assertGreater(metricas([r])['error_evento_pct'], 0)

    def test_instrumentacion_no_cambia_escenarios(self):
        with tempfile.TemporaryDirectory() as d:
            for tipo in ('libre', 'ocupado', 'datos_insuficientes', 'herramienta_lenta'):
                r = ejecutar(tipo, 'doble', Path(d)/'trazas.jsonl')
                self.assertTrue(all(r['evaluacion'].values()), tipo)
                self.assertGreater(r['duracion_ms'], 0)
                self.assertEqual(r['tokens'], 0)
                self.assertTrue(any(e['tipo'] == 'herramienta' for e in r['eventos']))


class PruebasTrazasEP3(unittest.TestCase):
    def test_excepcion_omite_mensaje_privado_y_conserva_tipo(self):
        with self.assertRaises(ConnectionError):
            with trazar(persistir=False) as t:
                with paso('herramienta', 'consultar'):
                    raise ConnectionError('ana@example.com CLAVE-MUY-SECRETA')
        texto = json.dumps(t.datos)
        self.assertNotIn('ana@example.com', texto)
        self.assertNotIn('CLAVE-MUY-SECRETA', texto)
        self.assertEqual(t.datos['estado'], 'error')
        self.assertEqual(t.datos['eventos'][0]['error_tipo'], 'ConnectionError')

    def test_trazas_concurrentes_no_mezclan_eventos(self):
        def turno(i):
            with trazar(caso=f'caso_{i}', persistir=False) as t:
                with paso('sistema', f'evento_{i}'):
                    pass
            return t.datos
        with ThreadPoolExecutor(max_workers=4) as pool:
            trazas = list(pool.map(turno, range(12)))
        self.assertEqual(len({r['trace_id'] for r in trazas}), 12)
        for i, r in enumerate(trazas):
            self.assertEqual(r['eventos'][0]['nombre'], f'evento_{i}')

    def test_fallo_de_escritura_no_interrumpe_agente(self):
        with patch.dict('os.environ', {'OBSERVABILIDAD_ACTIVA': 'true'}), patch('observabilidad.os.open', side_effect=PermissionError):
            with trazar(archivo=Path(tempfile.gettempdir())/'ep3-fallo.jsonl') as t:
                t.evaluar({'completo': True})
        self.assertFalse(t.datos['persistida'])
        self.assertEqual(t.datos['estado'], 'ok')

    def test_importacion_rechaza_nan_duplicados_y_esquema_incorrecto(self):
        r = registro(True)
        with self.assertRaises(ValueError):
            leer_jsonl(json.dumps(r)+'\n'+json.dumps(r))
        r['duracion_ms'] = float('nan')
        with self.assertRaises(ValueError):
            leer_jsonl(json.dumps(r))
        with self.assertRaises(ValueError):
            leer_jsonl('{"version": 9}')


class PruebasDashboardEP3(unittest.TestCase):
    def setUp(self):
        self.client = servidor.app.test_client()
        self.env = patch.dict('os.environ', {'VERCEL': '', 'K_SERVICE': ''})
        self.env.start()
        self.addCleanup(self.env.stop)

    def test_local_accede_y_remoto_nube_no(self):
        self.assertEqual(self.client.get('/monitoreo/').status_code, 200)
        self.assertEqual(self.client.get('/monitoreo/', environ_overrides={'REMOTE_ADDR': '203.0.113.10'}).status_code, 404)
        self.assertEqual(self.client.get('/monitoreo/', headers={'Host': 'ajeno.example'}).status_code, 403)
        with patch.dict('os.environ', {'VERCEL': '1'}):
            self.assertEqual(self.client.get('/monitoreo/').status_code, 404)

    def test_importa_en_memoria_descarta_campos_privados_y_calcula(self):
        r = registro(True)
        r['mensaje'] = 'dato privado'
        r['eventos'][0]['argumentos'] = 'clave privada'
        respuesta = self.client.post('/monitoreo/analizar', data=json.dumps(r), content_type='text/plain')
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.json['resumen']['total']['precision_reglas_pct'], 100)
        self.assertNotIn('dato privado', respuesta.text)
        self.assertNotIn('clave privada', respuesta.text)
        self.assertIn("script-src 'self'", respuesta.headers['Content-Security-Policy'])

    def test_rechaza_origen_ajeno_archivo_invalido_y_exceso(self):
        self.assertEqual(self.client.post('/monitoreo/analizar', data='{}', headers={'Origin': 'https://ajeno.example'}).status_code, 403)
        self.assertEqual(self.client.post('/monitoreo/analizar', data='{}').status_code, 400)
        self.assertEqual(self.client.post('/monitoreo/analizar', data='a'*5_000_001).status_code, 413)
        self.assertEqual(self.client.get('/monitoreo/datos?fuente=../../.env').status_code, 400)
        self.assertEqual(self.client.get('/monitoreo/datos', headers={'Sec-Fetch-Site': 'cross-site'}).status_code, 403)


if __name__ == '__main__':
    unittest.main()

"""Conexión segura a Groq y ejecución local de campañas sin servicios reales."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
import agente
import campanas_groq
from dashboard_ep3 import crear_app
from observabilidad import trazar, paso


class PruebasGroqEP3(unittest.TestCase):
    def test_cliente_utiliza_certificados_del_sistema_con_tls_verificado(self):
        contexto, cliente = object(), Mock()
        with patch('agente.cargar'), patch('agente.ssl.create_default_context', return_value=contexto), \
                patch('httpx.Client', return_value=cliente) as http, patch('langchain_groq.ChatGroq') as groq:
            agente.crear_modelo(proveedor='groq')
        self.assertIs(http.call_args.kwargs['verify'], contexto)
        self.assertIs(groq.call_args.kwargs['http_client'], cliente)

    def test_boton_inicia_solo_groq_con_parametros_limitados(self):
        c = crear_app().test_client()
        with patch('campanas_groq.iniciar', return_value={'estado': 'ejecutando'}) as iniciar:
            r = c.post('/monitoreo/groq/ejecutar', json={'escenario': 'libre', 'repeticiones': 2})
        self.assertEqual(r.status_code, 202)
        iniciar.assert_called_once_with('libre', 2)
        with self.assertRaises(ValueError):
            campanas_groq.iniciar('escenario_inventado', 2)
        with self.assertRaises(ValueError):
            campanas_groq.iniciar('todos', 100)

    def test_rechaza_origen_ajeno_y_ejecucion_concurrente(self):
        c = crear_app().test_client()
        with patch('campanas_groq.iniciar') as iniciar:
            r = c.post('/monitoreo/groq/ejecutar', json={}, headers={'Origin': 'https://ajeno.example'})
        self.assertEqual(r.status_code, 403)
        iniciar.assert_not_called()
        with patch.object(campanas_groq, '_estado', {'estado': 'ejecutando'}):
            with self.assertRaises(RuntimeError):
                campanas_groq.iniciar()

    def test_campana_conserva_historial_y_publica_tokens_reportados(self):
        from observabilidad import guardar
        def ejecutar(tipo, modelo, archivo):
            self.assertEqual(modelo, 'groq')
            with trazar(tipo, modo='llm_real', persistir=False) as t:
                with paso('modelo', 'agente') as e:
                    e['tokens'] = {'entrada': 10, 'salida': 5, 'total': 15}
                t.evaluar({'regla': True})
            t.datos['persistida'] = guardar(t.datos, archivo)
            return t.datos
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            real = base / 'docs/evidencias/ep3/real'
            real.mkdir(parents=True)
            (real/'ejecuciones.jsonl').write_text('evidencia previa', encoding='utf-8')
            with patch.object(campanas_groq, 'BASE', base), patch.object(campanas_groq, '_estado', {'estado': 'ejecutando'}), \
                    patch('configuracion.cargar'), patch.dict('os.environ', {'GROQ_API_KEY': 'clave-ficticia', 'OBSERVABILIDAD_ACTIVA': 'true'}), \
                    patch('escenarios_ep3.ejecutar', side_effect=ejecutar):
                campanas_groq._ejecutar('prueba', ('libre',), 2)
                self.assertEqual(campanas_groq.estado()['estado'], 'completada')
            resumen = json.loads((real/'resumen.json').read_text(encoding='utf-8'))
            self.assertEqual(resumen['resumen']['total']['tokens_conocidos'], 30)
            self.assertEqual((real/'historico/antes-prueba.jsonl').read_text(encoding='utf-8'), 'evidencia previa')
            self.assertEqual(len((real/'ejecuciones.jsonl').read_text(encoding='utf-8').splitlines()), 2)

    def test_no_inicia_solicitudes_si_falta_clave(self):
        with patch.object(campanas_groq, '_estado', {'estado': 'ejecutando'}), \
                patch('configuracion.cargar'), patch.dict('os.environ', {'GROQ_API_KEY': ''}), \
                patch('escenarios_ep3.ejecutar') as ejecutar:
            campanas_groq._ejecutar('sin_clave', ('libre',), 1)
            self.assertEqual(campanas_groq.estado()['error_tipo'], 'GroqNoConfigurado')
        ejecutar.assert_not_called()


if __name__ == '__main__':
    unittest.main()

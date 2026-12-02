"""Instrumentación LangChain: metadatos y tiempos, sin prompts ni respuestas."""
import json
from langchain.agents.middleware import wrap_model_call, wrap_tool_call
from langchain_core.callbacks import BaseCallbackHandler
from observabilidad import paso, uso_mensaje


@wrap_model_call
def medir_modelo(request, handler):
    with paso('modelo', 'agente') as evento:
        respuesta = handler(request)
        mensajes = getattr(respuesta, 'result', [respuesta])
        usos = [uso_mensaje(m) for m in mensajes if getattr(m, 'type', '') == 'ai']
        evento['tokens'] = ({k: sum(u[k] for u in usos) for k in ('entrada', 'salida', 'total')}
                           if usos and all(u is not None for u in usos) else None)
        return respuesta


@wrap_tool_call
def medir_herramienta(request, handler):
    with paso('herramienta', request.tool_call['name']) as evento:
        respuesta = handler(request)
        contenido = getattr(respuesta, 'content', '')
        try:
            datos = json.loads(contenido) if isinstance(contenido, str) else {}
        except (ValueError, TypeError):
            datos = {}
        if getattr(respuesta, 'status', None) == 'error' or (isinstance(datos, dict) and datos.get('error')):
            evento.update(estado='error', error_tipo='ErrorHerramienta')
        return respuesta


class UsoClasificador(BaseCallbackHandler):
    """Recoge el consumo de la llamada de alcance, fuera del grafo del agente."""
    run_inline = True

    def __init__(self, evento):
        self.evento = evento

    def on_llm_end(self, response, **kwargs):
        usos = [uso_mensaje(g.message) for fila in response.generations for g in fila if hasattr(g, 'message')]
        self.evento['tokens'] = ({k: sum(u[k] for u in usos) for k in ('entrada', 'salida', 'total')}
                                if usos and all(u is not None for u in usos) else None)

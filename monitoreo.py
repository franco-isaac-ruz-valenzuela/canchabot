"""Dashboard EP3 restringido al equipo local; nunca expone trazas en la nube."""
from pathlib import Path
import os
from urllib.parse import urlsplit
from flask import Blueprint, abort, jsonify, request, send_from_directory
from observabilidad import BASE, MAX_IMPORTACION, leer_jsonl, ruta_viva, resumen

monitoreo = Blueprint('monitoreo', __name__, url_prefix='/monitoreo')


@monitoreo.before_request
def solo_local():
    if os.environ.get('VERCEL') or os.environ.get('K_SERVICE') or request.remote_addr not in ('127.0.0.1', '::1'):
        abort(404)
    if urlsplit(request.host_url).hostname not in ('127.0.0.1', 'localhost', '::1'):
        abort(403)
    # Evita que otro sitio use el navegador como puente hacia los registros locales.
    if request.headers.get('Sec-Fetch-Site') == 'cross-site':
        abort(403)
    if request.method == 'POST':
        origen = request.headers.get('Origin')
        if origen and origen != request.host_url.rstrip('/'):
            abort(403)
        request.max_content_length = MAX_IMPORTACION


@monitoreo.after_request
def proteger(respuesta):
    respuesta.headers['Content-Security-Policy'] = "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
    respuesta.headers['X-Frame-Options'] = 'DENY'
    respuesta.headers['Referrer-Policy'] = 'no-referrer'
    return respuesta


@monitoreo.get('/')
def pagina():
    return send_from_directory(BASE / 'frontend/monitoreo', 'index.html')


@monitoreo.get('/<archivo>')
def recurso(archivo):
    if archivo == 'metricas.js':
        return send_from_directory(BASE / 'frontend', archivo)
    if archivo not in ('monitoreo.css', 'monitoreo.js'):
        abort(404)
    return send_from_directory(BASE / 'frontend/monitoreo', archivo)


def respuesta_registros(contenido):
    try:
        registros = leer_jsonl(contenido)
        return jsonify(trazas=registros, resumen=resumen(registros))
    except ValueError as error:
        return jsonify(error=str(error)), 400


@monitoreo.get('/datos')
def datos():
    fuente = request.args.get('fuente', 'real')
    if fuente not in ('evidencias', 'real', 'vivo'):
        return jsonify(error='Fuente inválida.'), 400
    archivos = {'evidencias': BASE / 'docs/evidencias/ep3/ejecuciones.jsonl',
                'real': BASE / 'docs/evidencias/ep3/real/ejecuciones.jsonl', 'vivo': ruta_viva()}
    archivo = archivos[fuente]
    try:
        if not archivo.exists():
            return respuesta_registros('')
        # La fuente viva tiene rotación de 10 MB; mostrar la ventana reciente.
        if archivo.stat().st_size > 11_000_000:
            return jsonify(error='Archivo excesivo; importa un extracto de hasta 5 MB.'), 400
        lineas = archivo.read_text(encoding='utf-8').splitlines()[-2000:]
        contenido = '\n'.join(lineas)
        while len(contenido.encode('utf-8')) > MAX_IMPORTACION and lineas:
            lineas = lineas[1:]
            contenido = '\n'.join(lineas)
        return respuesta_registros(contenido)
    except (OSError, UnicodeError):
        return jsonify(error='No se pudo leer el archivo de trazas.'), 503


@monitoreo.post('/analizar')
def analizar():
    try:
        contenido = request.get_data().decode('utf-8-sig')
    except UnicodeError:
        return jsonify(error='El archivo debe usar UTF-8.'), 400
    # Se valida en memoria. La importación no modifica evidencias ni trazas vivas.
    return respuesta_registros(contenido)


@monitoreo.get('/groq/estado')
def estado_groq():
    from campanas_groq import estado
    return jsonify(estado())


@monitoreo.post('/groq/ejecutar')
def ejecutar_groq():
    from campanas_groq import iniciar
    datos = request.get_json(silent=True)
    if not isinstance(datos, dict):
        return jsonify(error='Se requiere un objeto JSON.'), 400
    try:
        return jsonify(iniciar(datos.get('escenario', 'todos'), datos.get('repeticiones', 2))), 202
    except ValueError as error:
        return jsonify(error=str(error)), 400
    except RuntimeError as error:
        return jsonify(error=str(error)), 409

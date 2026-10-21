"""Frontend local y API para probar CanchaBot. Ejecutar: python servidor.py."""
import json
import os
import re
import threading
import uuid
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta
from pathlib import Path
from flask import Flask, request, jsonify, send_from_directory, g, redirect
from autenticacion import verificar, SesionInvalida
from reservas import Reservas, CAMPOS, ZONA
from configuracion import cargar, crear_servicio, llm_configurado, proveedor_llm
from notificaciones import configurado as correo_configurado, enviar as enviar_correo
from webpay import PagosWebpay, RepositorioPagos, WebpayNoDisponible, habilitado as webpay_habilitado

BASE = Path(__file__).parent
cargar()
EN_NUBE = bool(os.environ.get('K_SERVICE') or os.environ.get('VERCEL'))
if EN_NUBE and (os.environ.get('AUTH_MODE') != 'firebase' or os.environ.get('DB_BACKEND') != 'firestore'):
    raise RuntimeError('El despliegue requiere AUTH_MODE=firebase y DB_BACKEND=firestore')
servicio = crear_servicio()
lock = threading.RLock()
app = Flask(__name__, static_folder=None)
app.config['MAX_CONTENT_LENGTH'] = 16000
_turnos = defaultdict(deque)
if os.environ.get('K_SERVICE') and (os.environ.get('AUTH_MODE') != 'firebase' or os.environ.get('DB_BACKEND') != 'firestore'):
    raise RuntimeError('El despliegue requiere AUTH_MODE=firebase y DB_BACKEND=firestore')


def conversar(cliente, mensaje):
    cargar()
    from alcance import permitido, RECHAZO
    if llm_configurado():
        from agente import construir, crear_modelo
        from langchain_core.messages import HumanMessage, messages_from_dict, messages_to_dict
        contexto = servicio.recordar(cliente)
        modelo = crear_modelo()
        if not permitido(mensaje, contexto, modelo):
            return RECHAZO
        historial = messages_from_dict(json.loads(contexto.get('historial_llm_json', '[]')))
        agente = construir(cliente, servicio, None, modelo=modelo, interfaz='web')
        resultado = agente.invoke({'messages': historial + [HumanMessage(content=mensaje)]},
                                  {'recursion_limit': 24})
        mensajes = resultado['messages'][-60:]
        while mensajes and mensajes[0].type != 'human':
            mensajes.pop(0)
        serializado = json.dumps(messages_to_dict(mensajes), ensure_ascii=False)
        while len(serializado.encode()) > 200000 and len(mensajes) > 2:
            mensajes.pop(0)
            while mensajes and mensajes[0].type != 'human':
                mensajes.pop(0)
            serializado = json.dumps(messages_to_dict(mensajes), ensure_ascii=False)
        contexto = servicio.recordar(cliente)
        contexto['historial_llm_json'] = serializado
        servicio.guardar(cliente, contexto)
        return resultado['messages'][-1].content
    if not permitido(mensaje):
        return RECHAZO
    # Guía determinista para probar el flujo; no se presenta como razonamiento de IA.
    contexto = servicio.recordar(cliente)
    fecha = re.search(r'\b(\d{4}-\d{2}-\d{2})\b', mensaje)
    hora = re.search(r'\b([01]?\d|2[0-3]):([0-5]\d)\b', mensaje)
    cancha = re.search(r'cancha\s*([1-5])\b', mensaje.lower())
    duracion = re.search(r'\b(60|90|120)\s*(?:min|minutos)\b', mensaje.lower())
    for clave, valor in [('fecha', fecha.group() if fecha else None),
                         ('hora', f'{int(hora[1]):02}:{hora[2]}' if hora else None),
                         ('cancha', int(cancha[1]) if cancha else None),
                         ('duracion', int(duracion[1]) if duracion else None)]:
        if valor is not None:
            contexto[clave] = valor
    servicio.guardar(cliente, contexto)
    if re.search(r'\b(pagar|pago|pagos|webpay)\b', mensaje.lower()):
        return ('Puedes usar «Confirmar y pagar con Webpay (prueba)» en la propuesta o '
                '«Pagar con Webpay (prueba)» en Mis reservas. Se abre el formulario de Transbank '
                'en ambiente de prueba, sin dinero real. Tu reserva sigue guardada si no completas el pago. '
                'No ingreses datos de tarjetas en este chat.')
    if re.search(r'\b(precio|precios|cuesta|tarifa|tarifas)\b', mensaje.lower()):
        return 'Tarifas por hora: ' + '; '.join(
            f'{c["nombre"]}: ${c["precio"]:,} CLP ({c["jugadores"]} jugadores)'.replace(',', '.')
            for c in CAMPOS.values()) + '. El total depende de la duración elegida.'
    if 'horarios' in mensaje.lower() and not fecha and not hora:
        return 'Abrimos de 08:00 a 23:00. Las reservas comienzan cada 30 minutos y duran 60, 90 o 120 minutos. Para consultar disponibilidad necesito cancha, fecha y hora.'
    if re.search(r'\b(cancelar|cancelación)\b', mensaje.lower()):
        return 'Abre Mis reservas, elige tu partido y pulsa Cancelar. Revisa el diálogo y confirma para liberar el horario.'
    if 'reservas' in mensaje.lower():
        filas = servicio.listar(cliente)
        return f'Tienes {sum(r["estado"] == "activa" for r in filas)} reservas activas. Puedes verlas y cancelarlas en «Mis reservas».'
    if 'memoria' in mensaje.lower() or 'recuerda' in mensaje.lower():
        resumen = {k: v for k, v in contexto.items() if k in ('fecha', 'hora', 'cancha', 'duracion', 'objetivo')}
        return 'Datos que recuerdo de esta sesión: ' + json.dumps(resumen, ensure_ascii=False)
    faltan = [k for k in ('fecha', 'hora', 'cancha', 'duracion') if not contexto.get(k)]
    if faltan:
        return 'Para preparar tu reserva me falta: ' + ', '.join(faltan) + '. Ejemplo: cancha 1, 2026-12-10 a las 19:00, 60 minutos. También puedes usar el formulario.'
    resultado = servicio.proponer(cliente, contexto['cancha'], contexto['fecha'] + ' ' + contexto['hora'], contexto['duracion'])
    servicio.evento(cliente, 'plan_demo', {'pasos': ['recuperar datos', 'consultar', 'proponer', 'esperar confirmación']})
    if 'error' in resultado:
        return 'Ese horario está ocupado. Consulta las alternativas en el formulario para elegir otro horario.'
    return f'La cancha {resultado["cancha"]} está disponible el {resultado["inicio"]} por ${resultado["precio_clp"]:,} CLP. Revisa la propuesta y pulsa «Confirmar reserva».'


@app.before_request
def autenticar():
    cargar()
    # El navegador de Transbank retorna sin el encabezado de Firebase.
    # Esta ruta solo procesa un token conocido y verifica el resultado con Webpay.
    if request.path == '/api/webpay/retorno':
        return
    if not request.path.startswith('/api/') or request.path == '/api/config':
        return
    if os.environ.get('AUTH_MODE', 'firebase') == 'demo' and not EN_NUBE:
        cliente = request.cookies.get('cancha_cliente', '')
        g.usuario = {'uid': cliente if re.fullmatch('[a-f0-9]{32}', cliente) else uuid.uuid4().hex, 'email': 'Modo demo local'}
    else:
        try:
            g.usuario = verificar(request.headers.get('Authorization'))
        except SesionInvalida as error:
            return jsonify(error=str(error)), 401
    if (g.usuario.get('email') and not g.usuario.get('email_verified')
            and os.environ.get('AUTH_MODE') != 'demo' and request.path != '/api/verificacion'):
        return jsonify(error='Abre el enlace de verificación de tu correo para continuar.'), 403
    if request.method == 'POST':
        origen = request.headers.get('Origin')
        proyecto = os.environ.get('FIREBASE_PROJECT_ID', '')
        permitidos = {'http://127.0.0.1:8000', 'http://localhost:8000',
                      f'https://{proyecto}.web.app', f'https://{proyecto}.firebaseapp.com'}
        permitidos.update(filter(None, os.environ.get('ALLOWED_ORIGINS', '').split(',')))
        permitidos.update('https://' + os.environ[k] for k in ('VERCEL_URL', 'VERCEL_PROJECT_PRODUCTION_URL') if os.environ.get(k))
        if origen and origen not in permitidos:
            return jsonify(error='Origen no permitido'), 403


@app.after_request
def cabeceras(respuesta):
    respuesta.headers['Cache-Control'] = 'no-store'
    respuesta.headers['X-Content-Type-Options'] = 'nosniff'
    if hasattr(g, 'usuario') and os.environ.get('AUTH_MODE') == 'demo':
        respuesta.set_cookie('cancha_cliente', g.usuario['uid'], httponly=True, samesite='Strict', max_age=2592000)
    return respuesta


@app.get('/')
def inicio():
    return send_from_directory(BASE / 'frontend', 'index.html')


@app.get('/app.js')
def javascript():
    return send_from_directory(BASE / 'frontend', 'app.js')


@app.get('/health')
def health():
    return jsonify(ok=True)


@app.get('/styles.css')
def estilos():
    return send_from_directory(BASE / 'frontend', 'styles.css')


@app.get('/media/<path:archivo>')
def fotografia(archivo):
    return send_from_directory(BASE / 'frontend' / 'media', archivo)


@app.get('/api/config')
def configuracion_publica():
    return jsonify(firebase={'apiKey': os.environ.get('FIREBASE_API_KEY', ''),
                             'authDomain': os.environ.get('FIREBASE_AUTH_DOMAIN', ''),
                             'projectId': os.environ.get('FIREBASE_PROJECT_ID', ''),
                             'appId': os.environ.get('FIREBASE_APP_ID', '')},
                   demo=os.environ.get('AUTH_MODE') == 'demo' and not EN_NUBE)


@app.get('/api/estado')
def estado():
    cliente = g.usuario['uid']
    contexto = servicio.recordar(cliente)
    publico = {k: v for k, v in contexto.items() if k in ('fecha', 'hora', 'cancha', 'duracion', 'objetivo')}
    return jsonify(canchas=CAMPOS, reservas=servicio.listar(cliente), propuesta=contexto.get('propuesta'),
                   contexto=publico, chat=contexto.get('chat_web', []), usuario=g.usuario,
                   modo=('IA configurada · ' + ('Groq' if proveedor_llm() == 'groq' else 'OpenAI')) if llm_configurado() else 'Demo guiada · sin LLM',
                   notificaciones={'configurado': correo_configurado(),
                                   'solo_prueba': os.environ.get('EMAIL_PROVIDER') != 'gmail' and bool(os.environ.get('EMAIL_TEST_RECIPIENT')),
                                   'activas': contexto.get('avisos_correo', True),
                                   'verificado': g.usuario.get('email_verified', False)},
                   webpay={'habilitado': webpay_habilitado(), 'ambiente': 'integracion'},
                   pagos=RepositorioPagos(servicio).listar_publicos(cliente),
                   fecha=datetime.now(ZONA).strftime('%Y-%m-%d'))


@app.route('/api/webpay/retorno', methods=['GET', 'POST'])
def retorno_webpay():
    datos = request.args if request.method == 'GET' else request.form
    token = datos.get('token_ws') or datos.get('TBK_TOKEN')
    try:
        if not token:
            raise ValueError('Retorno sin token')
        # Un retorno de abandono o timeout nunca solicita confirmar la transacción.
        confirmar = bool(datos.get('token_ws')) and not any(
            datos.get(k) for k in ('TBK_TOKEN', 'TBK_ORDEN_COMPRA', 'TBK_ID_SESION'))
        PagosWebpay(servicio).resolver(token, confirmar=confirmar)
        return redirect('/?webpay=retorno#reservas', code=303)
    except (ValueError, WebpayNoDisponible):
        return redirect('/?webpay=revisar#reservas', code=303)
    except Exception:
        return redirect('/?webpay=revisar#reservas', code=303)


@app.get('/api/verificacion')
def estado_verificacion():
    return jsonify(verificado=g.usuario.get('email_verified', False))


@app.post('/api/<accion>')
def operar(accion):
    cliente = g.usuario['uid']
    if not request.is_json:
        return jsonify(error='Se requiere JSON'), 400
    datos = request.get_json(silent=True)
    if not isinstance(datos, dict):
        return jsonify(error='Se requiere un objeto JSON'), 400
    try:
        with lock:
            if accion == 'webpay-crear':
                resultado = PagosWebpay(servicio).crear(cliente, datos.get('codigo'))
            elif accion == 'webpay-estado':
                pagos = PagosWebpay(servicio)
                codigo = datos.get('codigo', '')
                if not isinstance(codigo, str) or not re.fullmatch(r'[a-f0-9]{12}', codigo):
                    raise ValueError('Código de reserva inválido.')
                registro = pagos.repo.obtener(codigo)
                if not registro or registro['cliente'] != cliente or not registro.get('token'):
                    raise ValueError('Pago no encontrado para tu cuenta.')
                pagos.resolver(registro['token'], confirmar=False)
                resultado = {'pagos': pagos.repo.listar_publicos(cliente)}
            elif accion in ('verificacion-enviar', 'verificacion-confirmar'):
                return jsonify(error='La verificación ahora se realiza mediante el enlace de Firebase.'), 410
            elif accion == 'consulta':
                from consultas import registrar
                try:
                    resultado = registrar(servicio, g.usuario, datos.get('tema'), datos.get('mensaje'))
                except ValueError as error:
                    return jsonify(error=str(error)), 400
            elif accion == 'proponer':
                resultado = servicio.proponer(cliente, int(datos['cancha']), datos['inicio'], int(datos['duracion']))
                contexto = servicio.recordar(cliente)
                contexto.update(fecha=datos['inicio'][:10], hora=datos['inicio'][11:], cancha=int(datos['cancha']), duracion=int(datos['duracion']))
                servicio.guardar(cliente, contexto)
            elif accion == 'confirmar':
                resultado = servicio.confirmar(cliente, str(datos['token']))
                if resultado.get('estado') == 'activa':
                    resultado['notificacion'] = notificar(cliente, resultado, 'confirmacion')
            elif accion == 'cancelar':
                reserva = next((r for r in servicio.listar(cliente) if r['id'] == str(datos['codigo'])), None)
                resultado = servicio.cancelar(cliente, str(datos['codigo']))
                if resultado.get('cancelada') and reserva:
                    resultado['notificacion'] = notificar(cliente, reserva, 'cancelacion')
            elif accion == 'notificaciones':
                if not isinstance(datos.get('activas'), bool):
                    raise ValueError('Preferencia inválida')
                contexto = servicio.recordar(cliente)
                contexto['avisos_correo'] = datos['activas']
                servicio.guardar(cliente, contexto)
                resultado = {'activas': datos['activas']}
            elif accion == 'chat':
                mensaje = str(datos['mensaje']).strip()
                if not mensaje or len(mensaje) > 2000:
                    raise ValueError('Escribe un mensaje de hasta 2000 caracteres')
                cola = _turnos[cliente]
                ahora = time.monotonic()
                while cola and ahora - cola[0] > 60:
                    cola.popleft()
                if len(cola) >= 6:
                    return jsonify(error='Espera un momento: máximo 6 mensajes por minuto.'), 429
                cola.append(ahora)
                respuesta = conversar(cliente, mensaje)
                contexto = servicio.recordar(cliente)
                chat = contexto.get('chat_web', [])
                chat.extend([{'rol': 'user', 'texto': mensaje}, {'rol': 'assistant', 'texto': respuesta}])
                contexto['chat_web'] = chat[-40:]
                servicio.guardar(cliente, contexto)
                resultado = {'respuesta': respuesta}
            else:
                return jsonify(error='Ruta desconocida'), 404
        return jsonify(resultado)
    except WebpayNoDisponible as error:
        return jsonify(error=str(error)), 503
    except (ValueError, KeyError, TypeError) as error:
        if accion in ('webpay-crear', 'webpay-estado'):
            return jsonify(error=str(error) if isinstance(error, ValueError) else 'Revisa el código de reserva.'), 400
        if accion == 'chat':
            return jsonify(error='No pude procesar tu mensaje en este momento. ¿Puedes intentarlo de nuevo?'), 503
        return jsonify(error='Revisa cancha, fecha, hora, duración y los datos de la solicitud.'), 400
    except Exception as error:
        print('Error de API:', type(error).__name__, flush=True)
        body = getattr(error, 'body', None)
        proveedor = body.get('error', body) if isinstance(body, dict) else {}
        if accion == 'chat' and isinstance(proveedor, dict):
            if proveedor.get('code') in {'credit_balance_exhausted', 'insufficient_quota'}:
                return jsonify(error='OpenAI no tiene saldo disponible para la API. El administrador debe revisar la facturación de OpenAI. Puedes reservar con el formulario.'), 503
        if accion == 'chat' and getattr(error, 'status_code', None) == 401:
            return jsonify(error='El proveedor de IA rechazó la clave configurada. El administrador debe revisar la clave del backend. Puedes reservar con el formulario.'), 503
        if accion == 'chat' and getattr(error, 'status_code', None) == 429:
            return jsonify(error='Se alcanzó la cuota del proveedor de IA. Espera e intenta nuevamente; puedes reservar con el formulario.'), 429
        return jsonify(error='No fue posible completar la operación. Revisa tus reservas antes de volver a confirmar.'), 503


def notificar(cliente, reserva, tipo):
    try:
        if not servicio.recordar(cliente).get('avisos_correo', True):
            return {'estado': 'desactivado'}
        return enviar_correo(g.usuario, reserva, tipo)
    except Exception:
        return {'estado': 'fallido'}


if __name__ == '__main__':
    print('CanchaBot disponible en http://127.0.0.1:8000', flush=True)
    app.run(host='127.0.0.1', port=8000, debug=False)

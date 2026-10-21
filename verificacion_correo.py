"""Códigos de un solo uso, vinculados al UID y correo firmado por Firebase."""
import hashlib
import hmac
import os
import re
import secrets
import time
from google.cloud import firestore
from notificaciones import enviar_codigo


def huella(usuario, codigo, nonce):
    secreto = os.environ.get('EMAIL_OTP_SECRET')
    if not secreto:
        raise ValueError('La verificación de correo todavía no está configurada.')
    mensaje = '|'.join((usuario['uid'], usuario['email'].lower(), nonce, codigo))
    return hmac.new(secreto.encode(), mensaje.encode(), hashlib.sha256).hexdigest()


def validar_codigo(datos, usuario, codigo, ahora):
    if datos.get('email') != usuario['email'].lower():
        return False, 'Solicita un código para este correo.'
    if datos.get('verificado'):
        return False, 'Tu correo ya está verificado. Inicia sesión para continuar.'
    if datos.get('vence', 0) <= ahora:
        return False, 'El código venció. Solicita uno nuevo.'
    if datos.get('intentos', 0) >= 5:
        return False, 'Alcanzaste el límite de intentos. Solicita otro código.'
    datos['intentos'] = datos.get('intentos', 0) + 1
    if not re.fullmatch(r'\d{6}', codigo) or not hmac.compare_digest(
            datos.get('hash', ''), huella(usuario, codigo, datos.get('nonce', ''))):
        return False, 'El código no es correcto.'
    datos.update(verificado=True, verificado_en=ahora)
    datos.pop('hash', None)
    datos.pop('nonce', None)
    return True, ''


def registro(servicio, usuario):
    return servicio.db.collection('verificaciones_correo').document(usuario['uid'])


def esta_verificado(servicio, usuario):
    if usuario.get('email_verified'):
        return True
    datos = registro(servicio, usuario).get().to_dict() or {}
    return bool(datos.get('verificado') and datos.get('email') == usuario.get('email', '').lower())


def solicitar(servicio, usuario):
    if not usuario.get('email'):
        raise ValueError('Tu cuenta no tiene un correo electrónico.')
    prueba = os.environ.get('EMAIL_TEST_RECIPIENT', '')
    if prueba and prueba.lower() != usuario['email'].lower():
        raise ValueError('El envío está en prueba y todavía no está habilitado para este correo.')
    codigo = f'{secrets.randbelow(1000000):06d}'
    nonce = secrets.token_hex(16)
    digest = huella(usuario, codigo, nonce)
    ref = registro(servicio, usuario)
    ahora = time.time()

    @firestore.transactional
    def guardar(tx):
        anterior = ref.get(transaction=tx).to_dict() or {}
        if ahora - anterior.get('enviado_en', 0) < 60:
            raise ValueError('Espera un minuto antes de solicitar otro código.')
        inicio = anterior.get('ventana', 0)
        cuenta = anterior.get('envios', 0) if ahora - inicio < 3600 else 0
        if cuenta >= 6:
            raise ValueError('Alcanzaste el límite de códigos. Intenta más tarde.')
        datos = {'email': usuario['email'].lower(), 'hash': digest, 'nonce': nonce,
                 'vence': ahora + 600, 'enviado_en': ahora, 'intentos': 0,
                 'verificado': False, 'ventana': inicio if cuenta else ahora, 'envios': cuenta + 1}
        tx.set(ref, datos)

    guardar(servicio.db.transaction())
    if not enviar_codigo(usuario['email'], codigo, nonce):
        raise ValueError('No pudimos enviar el código. Espera un minuto e intenta nuevamente.')
    return {'enviado': True, 'vence_en': 600}


def confirmar(servicio, usuario, codigo):
    ref = registro(servicio, usuario)

    @firestore.transactional
    def comprobar(tx):
        datos = ref.get(transaction=tx).to_dict() or {}
        valido, error = validar_codigo(datos, usuario, codigo, time.time())
        if datos:
            tx.set(ref, datos)
        return valido, error

    valido, error = comprobar(servicio.db.transaction())
    if not valido:
        raise ValueError(error)
    return {'verificado': True}

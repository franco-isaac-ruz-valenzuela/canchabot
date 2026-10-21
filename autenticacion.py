"""Verifica tokens firmados por Firebase. El cliente nunca decide su propio UID."""
import os
import threading
import requests
from cachecontrol import CacheControl
from google.auth.transport.requests import Request
from google.oauth2.id_token import verify_firebase_token

_lock = threading.Lock()
_request = Request(session=CacheControl(requests.Session()))


class SesionInvalida(Exception):
    pass


def verificar(cabecera):
    if not cabecera or not cabecera.startswith('Bearer '):
        raise SesionInvalida('Inicia sesión para acceder a tus reservas.')
    token = cabecera[7:].strip()
    if not token or len(token) > 16000:
        raise SesionInvalida('Sesión inválida. Vuelve a iniciar sesión.')
    try:
        proyecto = os.environ['FIREBASE_PROJECT_ID']
        with _lock:
            datos = verify_firebase_token(token, _request, audience=proyecto)
        # La firma y expiración se verifican con certificados públicos cacheados.
        if datos.get('iss') != 'https://securetoken.google.com/' + proyecto:
            raise ValueError('Emisor inválido')
        uid = datos['sub']
        if not isinstance(uid, str) or '/' in uid or len(uid) > 128:
            raise ValueError('UID inválido')
        return {'uid': uid, 'email': datos.get('email', ''), 'email_verified': datos.get('email_verified') is True}
    except Exception:
        raise SesionInvalida('Sesión inválida o vencida. Vuelve a iniciar sesión.') from None

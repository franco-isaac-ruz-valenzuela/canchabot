"""Protecciones de entrada: evita conservar credenciales o tarjetas en mensajes.

Es una defensa acotada por patrones, no una garantía de detección de todo dato
personal. No inspecciona ni transmite las claves de configuración del servidor.
"""
import re
import unicodedata

AVISO_PRIVACIDAD = ('Por seguridad, no envíes números de tarjeta, CVV ni contraseñas en el chat '
                    'o en Contacto. Retira esos datos y vuelve a escribir tu consulta. '
                    'Los pagos se ingresan únicamente en Webpay de prueba.')


def normalizar(texto):
    return ''.join(c for c in unicodedata.normalize('NFKD', texto.lower()) if not unicodedata.combining(c))


def luhn(numero):
    numeros = [int(c) for c in numero]
    return sum((n*2-9 if n*2 > 9 else n*2) if i % 2 == len(numeros) % 2 else n
               for i, n in enumerate(numeros)) % 10 == 0


def contiene_sensible(texto):
    if not isinstance(texto, str):
        return False
    t = normalizar(texto)
    if re.search(r'\b(?:cvv|cvc|codigo de seguridad)\s*[:=]?\s*[0-9]{3,4}\b', t):
        return True
    if re.search(r'\b(?:gsk_|sk-)[a-z0-9_-]{20,}', t):
        return True
    if re.search(r'\b(?:mi\s+)?(?:contrasena|password|clave)\s+(?:es\s+|[:=]\s*)[^\s?]{6,}', t):
        return True
    for candidato in re.findall(r'(?<![0-9])(?:[0-9][ -]?){12,18}[0-9](?![0-9])', texto):
        numero = re.sub('[^0-9]', '', candidato)
        if 13 <= len(numero) <= 19 and len(set(numero)) > 1 and luhn(numero):
            return True
    return False


def mensajes_sin_sensibles(mensajes):
    """Redacta texto sensible al reenviar historiales anteriores a la protección."""
    seguros = []
    for mensaje in mensajes:
        contenido = getattr(mensaje, 'content', '')
        if contiene_sensible(contenido):
            mensaje = mensaje.model_copy(update={'content': '[Dato sensible omitido por seguridad.]'})
        seguros.append(mensaje)
    return seguros

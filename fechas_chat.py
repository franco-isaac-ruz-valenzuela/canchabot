"""Fechas breves en español, con aclaración de contradicciones del calendario."""
from datetime import date, timedelta
import re
import unicodedata

DIAS = ('lunes', 'martes', 'miercoles', 'jueves', 'viernes', 'sabado', 'domingo')
NOMBRES_DIAS = ('lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado', 'domingo')
MESES = ('enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre')
PATRON = (r'(?:(?:para\s+)?el\s+|este\s+)?'
          r'(?:(?P<dia>'+'|'.join(DIAS)+r')\s*)?'
          r'(?P<numero>\d{1,2})?(?:\s+de\s+(?P<mes>'+'|'.join(MESES)+r'))?'
          r'(?:\s+de\s+(?P<ano>\d{4}))?')


def normalizar(texto):
    return ''.join(c for c in unicodedata.normalize('NFD', texto.strip().lower()) if not unicodedata.combining(c)).strip(' .!?¿¡')


def fragmento_fecha(texto):
    """Acepta frases de reserva completas sin ignorar instrucciones adicionales.

    Las variantes de «para» son errores de escritura acotados. El fragmento
    restante siempre debe satisfacer el contrato estricto de fecha.
    """
    t = normalizar(texto)
    m = re.fullmatch(
        r'(?:(?:por favor|porfa)[,\s]+)?'
        r'(?:(?:dame|deme|quiero|quisiera|necesito|busco|reserva|reservame|reservar)\s+'
        r'(?:(?:una|otra|la)(?:\s+(?:cancha|reserva))?\s+|(?:cancha|reserva)\s+|reservar\s+)?'
        r'|(?:mejor|cambiala|cambialo)\s+)'
        r'(?:para|oara|pra)\s+(?P<fecha>.+?)(?:,?\s+por favor)?', t)
    return m['fecha'] if m else t


def es_respuesta_fecha(texto):
    t = fragmento_fecha(texto)
    if t in ('60', '90', '120'):
        return False  # Respuestas de duración, no días del mes.
    if t in ('hoy', 'manana', 'pasado manana', 'pasadomanana'):
        return True
    if re.fullmatch(r'\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}(?:/\d{4})?', t):
        return True
    m = re.fullmatch(PATRON, t)
    return bool(m and (m['dia'] or m['numero']))


def interpretar_fecha(texto, hoy):
    """Retorna (ISO o None, aclaración o None). Nunca corrige en silencio un día."""
    t = fragmento_fecha(texto)
    relativos = {'hoy': 0, 'manana': 1, 'pasado manana': 2, 'pasadomanana': 2}
    if t in relativos:
        return (hoy+timedelta(days=relativos[t])).isoformat(), None
    try:
        if re.fullmatch(r'\d{4}-\d{2}-\d{2}', t):
            return date.fromisoformat(t).isoformat(), None
        if re.fullmatch(r'\d{1,2}/\d{1,2}(?:/\d{4})?', t):
            partes = list(map(int, t.split('/')))
            return date(partes[2] if len(partes) == 3 else hoy.year, partes[1], partes[0]).isoformat(), None
        m = re.fullmatch(PATRON, t)
        if not m or not (m['dia'] or m['numero']):
            return None, None
        if not m['numero']:
            if m['mes'] or m['ano']:
                return None, '¿Qué día del mes quieres reservar?'
            delta = (DIAS.index(m['dia'])-hoy.weekday()) % 7
            return (hoy+timedelta(days=delta)).isoformat(), None
        fecha = date(int(m['ano']) if m['ano'] else hoy.year,
                     MESES.index(m['mes'])+1 if m['mes'] else hoy.month, int(m['numero']))
        if m['dia'] and fecha.weekday() != DIAS.index(m['dia']):
            alternativa = fecha+timedelta(days=(DIAS.index(m['dia'])-fecha.weekday()) % 7)
            return None, (f'El {fecha.day} de {MESES[fecha.month-1]} de {fecha.year} cae '
                          f'{NOMBRES_DIAS[fecha.weekday()]}, no {m["dia"]}. '
                          f'¿Quieres el {NOMBRES_DIAS[fecha.weekday()]} {fecha.isoformat()} '
                          f'o el {NOMBRES_DIAS[alternativa.weekday()]} {alternativa.isoformat()}?')
        return fecha.isoformat(), None
    except ValueError:
        return None, 'Esa fecha no es válida. Indica día, mes y año para poder corregirla.'

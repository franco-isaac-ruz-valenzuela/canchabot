"""Horas breves de conversación. Las horas ambiguas requieren aclaración."""
import re
from fechas_chat import normalizar

PATRON_HORA = (r'(?:(?:mejor|quiero|puede ser|podria ser|cambiala|cambialo)\s+)?'
               r'(?P<prefijo>(?:a|para)\s+las?\s*)?'
               r'(?P<hora>[0-2]?\d)(?::(?P<minuto>[0-5]\d))?'
               r'(?:\s*(?P<periodo>am|pm|a\.\s*m|p\.\s*m|de la manana|de la tarde|de la noche|de la madrugada|del mediodia))?')


def es_respuesta_hora(texto):
    t = normalizar(texto)
    m = re.fullmatch(PATRON_HORA, t)
    return bool(m and (m['prefijo'] or m['minuto'] or m['periodo']))


def interpretar_hora(texto):
    """Devuelve (hora HH:MM, aclaración, opción única que admite confirmación)."""
    m = re.fullmatch(PATRON_HORA, normalizar(texto))
    if not m:
        return None, None, None
    h, minuto = int(m['hora']), int(m['minuto'] or 0)
    periodo = m['periodo']
    if h > 23 or (periodo and h > 12):
        return None, 'Indica la hora en formato de 24 horas, por ejemplo 19:00.', None
    if periodo:
        if periodo in ('am', 'a. m', 'a.m', 'de la manana', 'de la madrugada'):
            h %= 12
        elif periodo == 'de la noche' and h == 12:
            h = 0
        else:
            h = h % 12 + 12
        return f'{h:02}:{minuto:02}', None, None
    # HH:MM con cero inicial es una hora explícita de 24 horas.
    if h > 12 or h == 0 or (len(m['hora']) == 2 and m['hora'].startswith('0') and m['minuto']):
        return f'{h:02}:{minuto:02}', None, None
    if h == 12:
        return None, '¿Te refieres a las 12:00 del mediodía? A medianoche el complejo está cerrado.', '12:00'
    manana, tarde = f'{h:02}:{minuto:02}', f'{h+12:02}:{minuto:02}'
    if h < 8:
        return None, (f'¿Te refieres a las {tarde} ({h} de la tarde o noche)? '
                      f'A las {manana} el complejo todavía está cerrado.'), tarde
    return None, f'¿Te refieres a las {manana} de la mañana o a las {tarde} de la tarde o noche?', None

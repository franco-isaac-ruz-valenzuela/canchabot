"""Historial por similitud de conceptos del dominio, persistido por usuario.

Codificador local y explicable: sinónimos comparten dimensión y se comparan
por coseno. No es un modelo neuronal ni interpreta semántica de dominio abierto.
"""
import math
import re
import unicodedata
import uuid
from collections import Counter
from datetime import datetime
from reservas import ZONA

VERSION = 'conceptos-cancha-v1'
MAX_RECUERDOS = 80
CONCEPTOS = {
    'reserva': ('reserva', 'reservas', 'reservar', 'cita', 'citas', 'agendar', 'agenda'),
    'cancelacion': ('cancelar', 'cancelacion', 'cancelada', 'anular', 'anulacion', 'suspender'),
    'precio': ('precio', 'precios', 'tarifa', 'tarifas', 'costo', 'costos', 'valor', 'barato', 'economico', 'presupuesto'),
    'disponibilidad': ('disponible', 'disponibilidad', 'libre', 'desocupada', 'cupo'),
    'conflicto': ('ocupada', 'ocupado', 'conflicto', 'solapamiento'),
    'alternativa': ('alternativa', 'alternativas', 'opcion', 'opciones', 'reprogramar', 'cambiar'),
    'cancha': ('cancha', 'canchas', 'campo', 'campos', 'pista', 'pistas'),
    'norte': ('norte',), 'sur': ('sur',), 'oriente': ('oriente',),
    'poniente': ('poniente',), 'central': ('central',),
    'horario': ('hora', 'horas', 'horario', 'horarios', 'turno'),
    'nocturno': ('noche', 'nocturno', 'nocturna', 'tarde'),
    'duracion': ('duracion', 'minuto', 'minutos'),
    'capacidad': ('capacidad', 'jugadores', 'personas', 'equipo', 'grupo'),
    'confirmacion': ('confirmar', 'confirmacion', 'confirmada', 'confirmado'),
    'preferencia': ('prefiero', 'preferencia', 'habitual', 'siempre', 'suelo'),
}
INDICE = {palabra: concepto for concepto, palabras in CONCEPTOS.items() for palabra in palabras}


def vectorizar(texto):
    texto = ''.join(c for c in unicodedata.normalize('NFD', texto.lower())
                    if unicodedata.category(c) != 'Mn')
    return dict(Counter(INDICE[p] for p in re.findall(r'[a-z]+', texto) if p in INDICE))


def coseno(a, b):
    norma = math.sqrt(sum(v*v for v in a.values()) * sum(v*v for v in b.values()))
    return sum(v * b.get(k, 0) for k, v in a.items()) / norma if norma else 0.0


def guardar_experiencia(servicio, cliente, texto):
    texto = texto.strip()
    if not 5 <= len(texto) <= 700:
        raise ValueError('El recuerdo debe contener entre 5 y 700 caracteres.')
    vector = vectorizar(texto)
    if not vector:
        raise ValueError('El recuerdo no contiene conceptos del complejo.')
    contexto = servicio.recordar(cliente)
    recuerdos = contexto.get('recuerdos_semanticos', [])
    existente = next((r for r in recuerdos if r['texto'] == texto), None)
    if existente:
        return {'id': existente['id'], 'guardado': True, 'repetido': True}
    recuerdo = {'id': uuid.uuid4().hex, 'texto': texto, 'vector': vector,
                'version': VERSION, 'fecha': datetime.now(ZONA).isoformat()}
    contexto['recuerdos_semanticos'] = (recuerdos + [recuerdo])[-MAX_RECUERDOS:]
    servicio.guardar(cliente, contexto)
    return {'id': recuerdo['id'], 'guardado': True}


def recuperar_experiencias(servicio, cliente, consulta, limite=3):
    if not 1 <= limite <= 5:
        raise ValueError('El límite debe estar entre 1 y 5.')
    vector = vectorizar(consulta)
    resultados = []
    for recuerdo in servicio.recordar(cliente).get('recuerdos_semanticos', []):
        # Recodificar permite actualizar el vocabulario sin migrar datos.
        puntuacion = coseno(vector, vectorizar(recuerdo['texto']))
        if puntuacion >= 0.25:
            resultados.append({'id': recuerdo['id'], 'texto': recuerdo['texto'],
                               'similitud': round(puntuacion, 4), 'fecha': recuerdo['fecha']})
    return sorted(resultados, key=lambda r: (r['similitud'], r['fecha']), reverse=True)[:limite]

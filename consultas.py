"""Registro privado de consultas de usuarios autenticados."""
import time
import uuid
from google.cloud import firestore

TEMAS = {'Consulta sobre reservas', 'Cancelación', 'Mi cuenta', 'Información de canchas'}


def registrar(servicio, usuario, tema, mensaje):
    if tema not in TEMAS or not isinstance(mensaje, str) or not 10 <= len(mensaje.strip()) <= 2000:
        raise ValueError('Elige un tema y escribe entre 10 y 2000 caracteres.')
    codigo = uuid.uuid4().hex[:12]
    ahora = time.time()
    limite = servicio.db.collection('limites_consultas').document(usuario['uid'])
    consulta = servicio.db.collection('consultas').document(codigo)

    @firestore.transactional
    def guardar(tx):
        datos = limite.get(transaction=tx).to_dict() or {}
        if ahora - datos.get('ultimo', 0) < 60:
            raise ValueError('Espera un minuto antes de registrar otra consulta.')
        inicio = datos.get('ventana', 0)
        cuenta = datos.get('cantidad', 0) if ahora - inicio < 3600 else 0
        if cuenta >= 6:
            raise ValueError('Alcanzaste el límite de consultas. Intenta más tarde.')
        tx.set(limite, {'ultimo': ahora, 'ventana': inicio if cuenta else ahora, 'cantidad': cuenta + 1})
        tx.set(consulta, {'uid': usuario['uid'], 'email': usuario.get('email', ''),
                         'tema': tema, 'mensaje': mensaje.strip(), 'creada_en': ahora, 'estado': 'registrada'})

    guardar(servicio.db.transaction())
    return {'codigo': codigo, 'estado': 'registrada'}

"""Adaptador Firestore: documento de agenda por cancha y día para serializar reservas."""
import os
import json
import uuid
from datetime import datetime
from google.cloud import firestore
from google.cloud.firestore_v1.base_query import FieldFilter
from reservas import Reservas, CAMPOS, ZONA


class FirestoreReservas(Reservas):
    def __init__(self):
        proyecto = os.environ.get('FIREBASE_PROJECT_ID')
        if not proyecto:
            raise ValueError('Configura FIREBASE_PROJECT_ID')
        secreto = os.environ.get('FIREBASE_SERVICE_ACCOUNT_JSON')
        if secreto:
            from google.oauth2 import service_account
            credenciales = service_account.Credentials.from_service_account_info(json.loads(secreto))
            self.db = firestore.Client(project=proyecto, credentials=credenciales)
        else:
            self.db = firestore.Client(project=proyecto)

    def recordar(self, cliente):
        doc = self.db.collection('contextos').document(cliente).get()
        return doc.to_dict() or {}

    def guardar(self, cliente, datos):
        self.db.collection('contextos').document(cliente).set(datos)

    def evento(self, cliente, accion, resultado):
        self.db.collection('eventos').add({'fecha': datetime.now(ZONA).isoformat(),
                                         'cliente': cliente, 'accion': accion, 'resultado': resultado})

    def agenda(self, cancha, inicio):
        return self.db.collection('agendas').document(f'{cancha}_{inicio[:10]}')

    @staticmethod
    def conflicto(intervalos, inicio, fin):
        return any(r['inicio'] < fin and r['fin'] > inicio for r in intervalos)

    def consultar(self, cancha, inicio, duracion=60):
        inicio, fin = self.validar(cancha, inicio, duracion)
        datos = self.agenda(cancha, inicio).get().to_dict() or {}
        return {'cancha': cancha, 'inicio': inicio, 'fin': fin, 'duracion': duracion,
                'precio_clp': CAMPOS[cancha]['precio'] * duracion // 60,
                'disponible': not self.conflicto(datos.get('intervalos', []), inicio, fin)}

    def confirmar(self, cliente, token):
        contexto_ref = self.db.collection('contextos').document(cliente)
        codigo = uuid.uuid4().hex[:12]
        reserva_ref = self.db.collection('reservas').document(codigo)

        @firestore.transactional
        def ejecutar(tx):
            contexto = contexto_ref.get(transaction=tx).to_dict() or {}
            oferta = contexto.get('propuesta')
            if not oferta or oferta['token'] != token:
                return {'error': 'No existe una propuesta vigente con ese código.'}
            inicio, fin = self.validar(oferta['cancha'], oferta['inicio'], oferta['duracion'])
            agenda_ref = self.agenda(oferta['cancha'], inicio)
            agenda = agenda_ref.get(transaction=tx).to_dict() or {}
            intervalos = agenda.get('intervalos', [])
            contexto.pop('propuesta', None)
            if self.conflicto(intervalos, inicio, fin):
                tx.set(contexto_ref, contexto)
                return {'error': 'El horario se ocupó. Solicita una nueva propuesta.'}
            reserva = {'id': codigo, 'cliente': cliente, 'cancha': oferta['cancha'],
                       'inicio': inicio, 'fin': fin, 'precio': oferta['precio_clp'], 'estado': 'activa'}
            intervalos.append({'id': codigo, 'inicio': inicio, 'fin': fin})
            tx.set(agenda_ref, {'intervalos': intervalos})
            tx.set(reserva_ref, reserva)
            tx.set(contexto_ref, contexto)
            return {'codigo': codigo, 'estado': 'activa', 'cancha': oferta['cancha'],
                    'inicio': inicio, 'fin': fin, 'precio_clp': oferta['precio_clp']}

        resultado = ejecutar(self.db.transaction())
        # La escritura de reserva ya quedó confirmada; un fallo de auditoría no la revierte.
        try:
            self.evento(cliente, 'confirmar', resultado)
        except Exception:
            print('Reserva procesada; no fue posible registrar el evento de auditoría.')
        return resultado

    def listar(self, cliente):
        consulta = self.db.collection('reservas').where(filter=FieldFilter('cliente', '==', cliente))
        return sorted([d.to_dict() for d in consulta.stream()], key=lambda r: r['inicio'])

    def cancelar(self, cliente, codigo):
        if '/' in codigo:
            return {'cancelada': False, 'codigo': codigo}
        ref = self.db.collection('reservas').document(codigo)

        @firestore.transactional
        def ejecutar(tx):
            reserva = ref.get(transaction=tx).to_dict()
            if not reserva or reserva['cliente'] != cliente or reserva['estado'] != 'activa':
                return {'cancelada': False, 'codigo': codigo}
            agenda_ref = self.agenda(reserva['cancha'], reserva['inicio'])
            agenda = agenda_ref.get(transaction=tx).to_dict() or {}
            intervalos = [r for r in agenda.get('intervalos', []) if r['id'] != codigo]
            tx.update(ref, {'estado': 'cancelada'})
            tx.set(agenda_ref, {'intervalos': intervalos})
            return {'cancelada': True, 'codigo': codigo}

        resultado = ejecutar(self.db.transaction())
        try:
            self.evento(cliente, 'cancelar', resultado)
        except Exception:
            print('Cancelación procesada; no fue posible registrar auditoría.')
        return resultado

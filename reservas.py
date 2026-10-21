"""Reglas y persistencia de un complejo deportivo simulado."""
import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

ZONA = ZoneInfo('America/Santiago')
CAMPOS = {1: {'nombre': 'Cancha Norte', 'jugadores': 10, 'precio': 25000},
          2: {'nombre': 'Cancha Sur', 'jugadores': 14, 'precio': 35000},
          3: {'nombre': 'Cancha Oriente', 'jugadores': 10, 'precio': 25000},
          4: {'nombre': 'Cancha Poniente', 'jugadores': 14, 'precio': 35000},
          5: {'nombre': 'Cancha Central', 'jugadores': 14, 'precio': 35000}}


class Reservas:
    def __init__(self, archivo='reservas.sqlite'):
        self.archivo = str(archivo)
        with self.conectar() as db:
            db.executescript('''
                CREATE TABLE IF NOT EXISTS reservas (
                    id TEXT PRIMARY KEY, cliente TEXT NOT NULL, cancha INTEGER NOT NULL,
                    inicio TEXT NOT NULL, fin TEXT NOT NULL, precio INTEGER NOT NULL,
                    estado TEXT NOT NULL DEFAULT 'activa');
                CREATE TABLE IF NOT EXISTS contexto (
                    cliente TEXT PRIMARY KEY, datos TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS eventos (
                    fecha TEXT NOT NULL, cliente TEXT NOT NULL, accion TEXT NOT NULL,
                    resultado TEXT NOT NULL);
            ''')

    @contextmanager
    def conectar(self):
        db = sqlite3.connect(self.archivo, timeout=10)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def recordar(self, cliente):
        with self.conectar() as db:
            fila = db.execute('SELECT datos FROM contexto WHERE cliente=?', (cliente,)).fetchone()
        return json.loads(fila['datos']) if fila else {}

    def guardar(self, cliente, datos):
        with self.conectar() as db:
            db.execute('INSERT OR REPLACE INTO contexto VALUES (?,?)',
                       (cliente, json.dumps(datos, ensure_ascii=False)))

    def evento(self, cliente, accion, resultado):
        with self.conectar() as db:
            db.execute('INSERT INTO eventos VALUES (?,?,?,?)',
                       (datetime.now(ZONA).isoformat(), cliente, accion,
                        json.dumps(resultado, ensure_ascii=False)))

    def validar(self, cancha, inicio, duracion):
        if cancha not in CAMPOS:
            raise ValueError('Selecciona una cancha del 1 al 5.')
        if duracion not in (60, 90, 120):
            raise ValueError('La duración debe ser 60, 90 o 120 minutos.')
        try:
            fecha = datetime.strptime(inicio, '%Y-%m-%d %H:%M').replace(tzinfo=ZONA)
        except ValueError:
            raise ValueError('Usa fecha y hora YYYY-MM-DD HH:MM.') from None
        fin = fecha + timedelta(minutes=duracion)
        if fecha <= datetime.now(ZONA):
            raise ValueError('La reserva debe ser para una fecha futura.')
        if fecha.minute not in (0, 30) or fecha.hour < 8 or fin.date() != fecha.date() or fin.hour > 23 or (fin.hour == 23 and fin.minute):
            raise ValueError('Atención de 08:00 a 23:00; inicios cada 30 minutos.')
        return fecha.strftime('%Y-%m-%d %H:%M'), fin.strftime('%Y-%m-%d %H:%M')

    @staticmethod
    def ocupado(db, cancha, inicio, fin):
        return db.execute('''SELECT id FROM reservas WHERE cancha=? AND estado='activa'
                          AND inicio < ? AND fin > ?''', (cancha, fin, inicio)).fetchone() is not None

    def consultar(self, cancha, inicio, duracion=60):
        inicio, fin = self.validar(cancha, inicio, duracion)
        with self.conectar() as db:
            libre = not self.ocupado(db, cancha, inicio, fin)
        return {'cancha': cancha, 'inicio': inicio, 'fin': fin, 'duracion': duracion,
                'precio_clp': CAMPOS[cancha]['precio'] * duracion // 60, 'disponible': libre}

    def alternativas(self, inicio, duracion=60):
        fecha = datetime.strptime(inicio, '%Y-%m-%d %H:%M')
        opciones = []
        for minutos in (0, 30, -30, 60, -60, 90, 120):
            for cancha in CAMPOS:
                try:
                    opcion = self.consultar(cancha, (fecha + timedelta(minutes=minutos)).strftime('%Y-%m-%d %H:%M'), duracion)
                    if opcion['disponible']:
                        opciones.append(opcion)
                except ValueError:
                    continue
        return opciones[:5]

    def proponer(self, cliente, cancha, inicio, duracion=60):
        oferta = self.consultar(cancha, inicio, duracion)
        contexto = self.recordar(cliente)
        contexto.pop('propuesta', None)
        if oferta['disponible']:
            oferta['token'] = uuid.uuid4().hex[:12]
            contexto['propuesta'] = oferta
        self.guardar(cliente, contexto)
        self.evento(cliente, 'proponer', oferta)
        return oferta if oferta['disponible'] else {'error': 'Horario ocupado', 'alternativas': self.alternativas(inicio, duracion)}

    def confirmar(self, cliente, token):
        contexto = self.recordar(cliente)
        oferta = contexto.get('propuesta')
        if not oferta or oferta['token'] != token:
            return {'error': 'No existe una propuesta vigente con ese código.'}
        inicio, fin = self.validar(oferta['cancha'], oferta['inicio'], oferta['duracion'])
        with self.conectar() as db:
            # Bloquea escritores antes de consultar para impedir reservas simultáneas.
            db.execute('BEGIN IMMEDIATE')
            if self.ocupado(db, oferta['cancha'], inicio, fin):
                resultado = {'error': 'El horario se ocupó. Solicita una nueva propuesta.'}
            else:
                codigo = uuid.uuid4().hex[:12]
                db.execute('INSERT INTO reservas VALUES (?,?,?,?,?,?,?)',
                           (codigo, cliente, oferta['cancha'], inicio, fin, oferta['precio_clp'], 'activa'))
                resultado = {'codigo': codigo, 'estado': 'activa', 'cancha': oferta['cancha'],
                             'inicio': inicio, 'fin': fin, 'precio_clp': oferta['precio_clp']}
            contexto.pop('propuesta', None)
            db.execute('INSERT OR REPLACE INTO contexto VALUES (?,?)', (cliente, json.dumps(contexto)))
        self.evento(cliente, 'confirmar', resultado)
        return resultado

    def listar(self, cliente):
        with self.conectar() as db:
            return [dict(f) for f in db.execute('SELECT * FROM reservas WHERE cliente=? ORDER BY inicio', (cliente,))]

    def cancelar(self, cliente, codigo):
        with self.conectar() as db:
            cursor = db.execute("UPDATE reservas SET estado='cancelada' WHERE id=? AND cliente=? AND estado='activa'", (codigo, cliente))
            resultado = {'cancelada': bool(cursor.rowcount), 'codigo': codigo}
        self.evento(cliente, 'cancelar', resultado)
        return resultado

"""Webpay Plus REST en integración. Este módulo no admite pagos de producción.

Las credenciales incluidas son las públicas de prueba de Transbank. El importe
proviene de la reserva y el pago solo se acredita por respuesta servidor/servidor.
"""
import json
import os
import re
import uuid
from datetime import datetime, timedelta
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from reservas import ZONA

HOST = 'https://webpay3gint.transbank.cl'
ENDPOINT = HOST + '/rswebpaytransaction/api/webpay/v1.2/transactions'
COMERCIO_PRUEBA = '597055555532'
CLAVE_PUBLICA_PRUEBA = '579B532A7440BB0C9079DED94D31EA1615BACEB56610332264630D42D0A36B1C'


class WebpayNoDisponible(Exception):
    """Fallo del proveedor sin información privada en el mensaje."""


def habilitado():
    return os.environ.get('WEBPAY_TEST_ENABLED', 'true').lower() in {'true', '1'}


def base_publica():
    base = os.environ.get('PUBLIC_BASE_URL', '').rstrip('/')
    if not base:
        dominio = os.environ.get('VERCEL_PROJECT_PRODUCTION_URL') or os.environ.get('VERCEL_URL')
        base = 'https://' + dominio if dominio else 'http://127.0.0.1:8000'
    partes = urlsplit(base)
    if (partes.username or partes.password or partes.query or partes.fragment or
            partes.path not in ('', '/') or not partes.hostname or
            not (partes.scheme == 'https' or
                 partes.scheme == 'http' and partes.hostname in {'localhost', '127.0.0.1'})):
        raise ValueError('Configura PUBLIC_BASE_URL con el origen HTTPS público del sitio.')
    return base


def validar_token(token):
    if not isinstance(token, str) or not re.fullmatch(r'[a-fA-F0-9]{64}', token):
        raise ValueError('Token de pago inválido.')
    return token


class ClienteWebpayPrueba:
    def _solicitar(self, metodo, token=None, datos=None):
        url = ENDPOINT + ('/' + validar_token(token) if token else '')
        cuerpo = json.dumps(datos).encode() if datos is not None else None
        peticion = Request(url, data=cuerpo, method=metodo, headers={
            'Tbk-Api-Key-Id': COMERCIO_PRUEBA,
            'Tbk-Api-Key-Secret': CLAVE_PUBLICA_PRUEBA,
            'Content-Type': 'application/json', 'Accept': 'application/json'})
        try:
            with urlopen(peticion, timeout=20) as respuesta:
                resultado = json.loads(respuesta.read(65536))
            if not isinstance(resultado, dict):
                raise ValueError('Respuesta inválida')
            return resultado
        except Exception:
            raise WebpayNoDisponible('Webpay de prueba no respondió. Revisa el estado antes de intentar otro pago.') from None

    def crear(self, orden, sesion, monto, retorno):
        return self._solicitar('POST', datos={'buy_order': orden, 'session_id': sesion,
                                             'amount': monto, 'return_url': retorno})

    def confirmar(self, token):
        return self._solicitar('PUT', token=token)

    def estado(self, token):
        return self._solicitar('GET', token=token)


class RepositorioPagos:
    """Un intento vigente por reserva, actualizado transaccionalmente."""
    def __init__(self, servicio):
        self.servicio = servicio
        self.nube = hasattr(servicio, 'db')
        if not self.nube:
            with servicio.conectar() as db:
                db.execute('CREATE TABLE IF NOT EXISTS pagos_webpay '
                           '(codigo TEXT PRIMARY KEY, token TEXT, cliente TEXT NOT NULL, datos TEXT NOT NULL)')

    def obtener(self, codigo):
        if self.nube:
            return self.servicio.db.collection('pagos_webpay').document(codigo).get().to_dict()
        with self.servicio.conectar() as db:
            fila = db.execute('SELECT datos FROM pagos_webpay WHERE codigo=?', (codigo,)).fetchone()
        return json.loads(fila['datos']) if fila else None

    def por_token(self, token):
        if self.nube:
            from google.cloud.firestore_v1.base_query import FieldFilter
            documentos = self.servicio.db.collection('pagos_webpay').where(
                filter=FieldFilter('token', '==', token)).limit(1).stream()
            return next((d.to_dict() for d in documentos), None)
        with self.servicio.conectar() as db:
            fila = db.execute('SELECT datos FROM pagos_webpay WHERE token=?', (token,)).fetchone()
        return json.loads(fila['datos']) if fila else None

    def mutar(self, codigo, transformar):
        if self.nube:
            from google.cloud import firestore
            ref = self.servicio.db.collection('pagos_webpay').document(codigo)

            @firestore.transactional
            def ejecutar(tx):
                previo = ref.get(transaction=tx).to_dict()
                nuevo = transformar(previo)
                tx.set(ref, nuevo)
                return nuevo
            return ejecutar(self.servicio.db.transaction())
        with self.servicio.conectar() as db:
            db.execute('BEGIN IMMEDIATE')
            fila = db.execute('SELECT datos FROM pagos_webpay WHERE codigo=?', (codigo,)).fetchone()
            nuevo = transformar(json.loads(fila['datos']) if fila else None)
            db.execute('INSERT OR REPLACE INTO pagos_webpay VALUES (?,?,?,?)',
                       (codigo, nuevo.get('token'), nuevo['cliente'], json.dumps(nuevo)))
            return nuevo

    def actualizar(self, registro, **cambios):
        def aplicar(previo):
            if not previo or previo['orden'] != registro['orden']:
                raise ValueError('El intento de pago ya no está vigente.')
            if previo['estado'] == 'pagado_prueba':
                return previo
            return {**previo, **cambios}
        return self.mutar(registro['codigo'], aplicar)

    def listar_publicos(self, cliente):
        if self.nube:
            from google.cloud.firestore_v1.base_query import FieldFilter
            filas = [d.to_dict() for d in self.servicio.db.collection('pagos_webpay').where(
                filter=FieldFilter('cliente', '==', cliente)).stream()]
        else:
            with self.servicio.conectar() as db:
                filas = [json.loads(f['datos']) for f in db.execute(
                    'SELECT datos FROM pagos_webpay WHERE cliente=?', (cliente,))]
        return {f['codigo']: {k: f[k] for k in ('estado', 'monto', 'orden')} for f in filas}


class PagosWebpay:
    def __init__(self, servicio, cliente_webpay=None):
        self.servicio = servicio
        self.repo = RepositorioPagos(servicio)
        self.cliente = cliente_webpay or ClienteWebpayPrueba()

    def cotizar_cancelacion(self, cliente, codigo):
        reserva = next((r for r in self.servicio.listar(cliente) if r['id'] == codigo and r['estado'] == 'activa'), None)
        if not reserva:
            raise ValueError('No existe una reserva activa propia para cancelar.')
        inicio = datetime.strptime(reserva['inicio'], '%Y-%m-%d %H:%M').replace(tzinfo=ZONA)
        restante = inicio - datetime.now(ZONA)
        if restante.total_seconds() <= 0:
            raise ValueError('No puedes cancelar un partido que ya comenzó.')
        monto = (reserva['precio'] * 20 + 99) // 100 if restante < timedelta(hours=4) else 0
        return {'codigo': codigo, 'monto': monto, 'porcentaje': 20, 'horas': 4,
                'inicio': reserva['inicio'], 'cancha': reserva['cancha'], 'ambiente': 'integracion'}

    def cancelar(self, cliente, codigo):
        if not any(r['id'] == codigo and r['estado'] == 'activa' for r in self.servicio.listar(cliente)):
            return {'cancelada': False, 'codigo': codigo}
        cotizacion = self.cotizar_cancelacion(cliente, codigo)
        if cotizacion['monto']:
            raise ValueError('Esta cancelación requiere pagar el cargo del 20% con Webpay de prueba.')
        return self.servicio.cancelar(cliente, codigo)

    def crear(self, cliente, codigo, concepto='reserva'):
        if concepto not in {'reserva', 'cancelacion'}:
            raise ValueError('Concepto de pago inválido.')
        if not habilitado():
            raise ValueError('Webpay de prueba está desactivado.')
        if not isinstance(codigo, str) or not re.fullmatch(r'[a-f0-9]{12}', codigo):
            raise ValueError('Código de reserva inválido.')
        reserva = next((r for r in self.servicio.listar(cliente) if r['id'] == codigo and r['estado'] == 'activa'), None)
        if not reserva:
            raise ValueError('No existe una reserva activa propia para pagar.')
        if reserva['inicio'] <= datetime.now(ZONA).strftime('%Y-%m-%d %H:%M'):
            raise ValueError('Solo puedes pagar reservas futuras.')
        codigo_reserva = codigo
        monto = reserva['precio']
        if concepto == 'cancelacion':
            monto = self.cotizar_cancelacion(cliente, codigo)['monto']
            if not monto:
                raise ValueError('La cancelación es gratuita; confirma sin pagar.')
            codigo = 'cancelacion_' + codigo
        previo = self.repo.obtener(codigo)
        if previo and previo['estado'] in {'pendiente', 'verificando'} and previo.get('token'):
            # Reconciliar antes de permitir otro intento evita repetir un pago aprobado.
            self.resolver(previo['token'], confirmar=False)
        nueva = {'codigo': codigo, 'cliente': cliente, 'monto': monto,
                 'concepto': concepto, 'reserva': codigo_reserva,
                 'orden': 'CB' + uuid.uuid4().hex[:24], 'sesion': uuid.uuid4().hex,
                 'estado': 'creando', 'fecha': datetime.now(ZONA).isoformat()}

        def reclamar(actual):
            if actual and (actual['estado'] not in {'rechazado', 'error_creacion'}):
                if (actual['estado'] == 'creando' and
                        datetime.fromisoformat(actual['fecha']) < datetime.now(ZONA) - timedelta(minutes=2)):
                    return nueva
                return actual
            return nueva
        registro = self.repo.mutar(codigo, reclamar)
        if registro['estado'] == 'pagado_prueba':
            raise ValueError('Esta reserva ya tiene un pago aprobado en pruebas.')
        if registro.get('token'):
            if registro['estado'] != 'pendiente':
                raise ValueError('El pago está en verificación. Revisa su estado antes de reintentar.')
            return self._redireccion(registro)
        if registro['orden'] != nueva['orden']:
            raise ValueError('El pago se está preparando. Intenta nuevamente en unos segundos.')
        try:
            resultado = self.cliente.crear(registro['orden'], registro['sesion'], registro['monto'],
                                           base_publica() + '/api/webpay/retorno')
            token = validar_token(resultado.get('token'))
            if urlsplit(resultado.get('url', '')).scheme != 'https' or urlsplit(resultado.get('url', '')).netloc != 'webpay3gint.transbank.cl':
                raise WebpayNoDisponible('Webpay devolvió una dirección de pago inesperada.')
            registro = self.repo.actualizar(registro, estado='pendiente', token=token, url=resultado['url'])
        except Exception:
            self.repo.actualizar(registro, estado='error_creacion')
            raise
        return self._redireccion(registro)

    @staticmethod
    def _redireccion(registro):
        return {'token': registro['token'], 'url': registro['url'], 'monto': registro['monto'], 'ambiente': 'integracion'}

    def resolver(self, token, confirmar=True):
        token = validar_token(token)
        registro = self.repo.por_token(token)
        if not registro:
            raise ValueError('Pago no encontrado.')
        if registro['estado'] == 'pagado_prueba':
            return self._completar(registro)
        registro = self.repo.actualizar(registro, estado='verificando')
        if registro['estado'] == 'pagado_prueba':
            return self._completar(registro)
        try:
            if confirmar:
                try:
                    resultado = self.cliente.confirmar(token)
                except WebpayNoDisponible:
                    # Puede haberse aprobado aunque la respuesta se haya perdido.
                    resultado = self.cliente.estado(token)
            else:
                resultado = self.cliente.estado(token)
        except Exception:
            # Mantener verificación bloquea un nuevo pago hasta conocer el resultado.
            raise WebpayNoDisponible('No pudimos verificar el pago. No se registró como aprobado.') from None
        coincide = (resultado.get('buy_order') == registro['orden'] and
                    resultado.get('session_id') == registro['sesion'] and
                    resultado.get('amount') == registro['monto'])
        if not coincide:
            raise WebpayNoDisponible('El resultado del pago requiere revisión.')
        if resultado.get('status') == 'AUTHORIZED' and type(resultado.get('response_code')) is int and resultado['response_code'] == 0:
            return self._completar(self.repo.actualizar(registro, estado='pagado_prueba'))
        if resultado.get('status') in {'FAILED', 'REVERSED', 'NULLIFIED'}:
            return self.repo.actualizar(registro, estado='rechazado')
        if resultado.get('status') == 'INITIALIZED':
            return self.repo.actualizar(registro, estado='pendiente')
        # Estado desconocido o AUTHORIZED inconsistente: no permitir otro cobro.
        raise WebpayNoDisponible('El resultado del pago requiere revisión.')

    def _completar(self, registro):
        if registro.get('concepto') == 'cancelacion' and registro['estado'] == 'pagado_prueba':
            # Idempotente: un retorno repetido puede completar una escritura interrumpida.
            self.servicio.cancelar(registro['cliente'], registro['reserva'])
        return registro

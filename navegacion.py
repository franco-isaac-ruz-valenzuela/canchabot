"""Ayuda sobre las secciones reales del sitio, independiente del proveedor de IA."""
import re
import unicodedata


def opciones_reserva(mensaje, respuesta, contexto):
    """Respuestas rápidas de orientación; no afirman disponibilidad ni confirman."""
    texto = ''.join(c for c in unicodedata.normalize('NFD', respuesta.lower())
                    if unicodedata.category(c) != 'Mn')
    if not re.search(r'\b(reserva|reservar|cancha|horario|duracion|partido)\b', texto):
        return []
    if re.search(r'\b(cancel|contacto|objeto)', texto):
        return []
    if contexto.get('propuesta'):
        return [{'destino': 'propuesta', 'etiqueta': 'Revisar y pagar con Webpay'},
                {'destino': 'elegir-cancha', 'etiqueta': 'Otra cancha'},
                {'destino': 'elegir-horario', 'etiqueta': 'Otro horario'},
                {'destino': 'elegir-duracion', 'etiqueta': 'Cambiar duración'}]
    opciones = []
    if re.search(r'(prefieres|te parece|quieres que|te propongo|\bopcion\b|confirmar)', texto):
        opciones.append({'destino': 'consulta', 'etiqueta': 'Consultar esa opción',
                         'mensaje': 'Consulta la disponibilidad de la opción que acabas de ofrecerme y prepara la propuesta. Si falta algún dato, pregúntamelo.'})
    opciones.extend([{'destino': 'elegir-cancha', 'etiqueta': 'Elegir cancha'},
                     {'destino': 'elegir-horario', 'etiqueta': 'Elegir fecha y hora'},
                     {'destino': 'elegir-duracion', 'etiqueta': 'Elegir duración'}])
    return opciones


def orientar(mensaje):
    texto = ''.join(c for c in unicodedata.normalize('NFD', mensaje.lower())
                    if unicodedata.category(c) != 'Mn')
    # Solo orientación: nunca ejecuta una reserva, un pago o una cancelación.
    rutas = [
        (r'\b(wifi|wi-fi|wi fi|wiffi|red inalambrica)\b',
         'No tengo información confirmada sobre el Wi-Fi ni su contraseña. Puedes consultar al personal del complejo o registrar tu consulta en Contacto.',
         'contacto', 'Consultar en Contacto'),
        (r'\b(camarines?|duchas?|estacionamiento|iluminacion|superficie|accesibilidad|rampas?|silla de ruedas|banos?|quinchos?|cesped|pasto sintetico|techadas?|botiquin|telefono|direccion|ubicacion)\b',
         'No tengo información confirmada sobre esa instalación o servicio del complejo. Puedes registrar tu consulta en Contacto; no quiero darte un dato inventado.',
         'contacto', 'Consultar en Contacto'),
        (r'\b(contacto|contactenos|contactanos|contactar|comunicarme|soporte)\b',
         'Puedes escribirnos en Contacto. Selecciona el tema, describe tu consulta y conserva el código que recibirás al registrarla.', 'contacto', 'Abrir Contacto'),
        (r'\b(aviso legal)\b', 'El aviso legal explica el carácter académico de CanchaBot y el uso de pagos de prueba.', 'aviso', 'Ver aviso legal'),
        (r'\b(terminos|condiciones)\b', 'Aquí puedes revisar las condiciones de uso, reserva, pago y cancelación del prototipo.', 'terminos', 'Ver términos y condiciones'),
        (r'\b(politica|politicas|cargo|cobro|cobran|cuesta|costo|penalizacion)\b.*\bcancel|\bcancel\w*\b.*\b(cargo|cobro|cobran|cuesta|costo|penalizacion|politica)\b',
         'Cancelar es gratis con 4 horas o más de anticipación. Si faltan menos de 4 horas, el cargo es del 20% del total, adicional si ya pagaste el partido. Se cancela tras aprobar el cargo en Webpay de prueba. No hay devolución automática y no puedes cancelar después del inicio.', 'cancelaciones', 'Ver política de cancelación'),
        (r'\b(envios?|entrega|confirmaciones|comprobante)\b', 'Las reservas confirmadas aparecen en Mis reservas con su código. No realizamos envíos de productos físicos; el aviso por correo depende del servicio de notificaciones.', 'confirmaciones', 'Ver confirmaciones de reserva'),
        (r'\b(pago seguro|pagos?|pagar|webpay)\b', 'Puedes pagar desde la propuesta o Mis reservas mediante Webpay de prueba, sin dinero real. Revisa el estado verificado antes de reintentar y no compartas datos bancarios en el chat.', 'pagos', 'Ver información de pagos'),
        (r'\b(historial)\b', 'En el historial puedes revisar tus reservas, incluidas las canceladas.', 'historial', 'Abrir historial'),
        (r'\b(mi cuenta|iniciar sesion|registrarme|registro|contrasena|acceder|cerrar sesion)\b', 'Tu cuenta utiliza correo y contraseña. Para reservar debes verificar tu correo. Tus reservas y conversaciones están asociadas a esa cuenta. Para salir utiliza Cerrar sesión en la parte superior.', 'cuenta', 'Ir a mi cuenta'),
        (r'\b(ayuda|preguntas frecuentes|faq)\b', 'En Ayuda encontrarás respuestas sobre reservas, duración, precios y cancelaciones. Para dejar una consulta utiliza Contacto.', 'ayuda', 'Abrir Ayuda'),
        (r'\b(sobre nosotros|quienes son|quienes somos|inicio)\b', 'En Inicio puedes conocer CanchaBot y los pasos para organizar tu partido.', 'inicio', 'Ir a Inicio'),
        (r'\b(catalogo|ver canchas|conocer canchas|tipos de cancha)\b', 'En Canchas puedes comparar fútbol 5 y fútbol 7, sus capacidades y tarifas, y consultar un horario antes de reservar.', 'canchas', 'Ver canchas'),
        (r'\b(mis reservas|ver reservas|donde.*reservas)\b', 'En Mis reservas puedes ver tus partidos, revisar pagos y abrir la confirmación de una cancelación.', 'reservas', 'Abrir Mis reservas'),
    ]
    for patron, respuesta, destino, etiqueta in rutas:
        if re.search(patron, texto):
            return {'respuesta': respuesta, 'acciones': [{'destino': destino, 'etiqueta': etiqueta}]}
    return None

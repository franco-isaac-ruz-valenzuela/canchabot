"""Plan operacional priorizado. El modelo elige herramientas según este contrato."""
MAX_REINTENTOS = 2
PASOS_RESERVA = ['recuperar experiencias', 'recuperar contexto', 'completar datos',
                 'consultar disponibilidad', 'si ocupado, ofrecer alternativas',
                 'crear propuesta con precio', 'pedir confirmación por código',
                 'revalidar y guardar reserva']


def crear_plan(objetivo, contexto, resultado=None, intentos=0):
    resultado = resultado or {}
    faltan = [k for k in ('fecha', 'hora', 'cancha', 'duracion') if not contexto.get(k)]
    pasos = list(PASOS_RESERVA)
    if resultado.get('disponible') is False or 'alternativas' in resultado:
        estado, siguiente = 'conflicto', 'ofrecer alternativas y esperar elección'
    elif resultado.get('error'):
        estado = 'pedir_correccion' if resultado.get('tipo') == 'validacion' else 'reintentar'
        siguiente = 'pedir datos corregidos' if estado == 'pedir_correccion' else 'informar fallo y reintentar consulta'
        if intentos >= MAX_REINTENTOS:
            estado, siguiente = 'detenido', 'informar límite y ofrecer formulario o nuevo turno'
    elif 'cancel' in objetivo.lower() or 'anular' in objetivo.lower():
        pasos = ['listar reservas propias', 'pedir código a cancelar', 'pedir confirmación', 'cancelar']
        estado, siguiente = 'cancelacion', pasos[0]
    elif faltan:
        estado, siguiente = 'datos_incompletos', 'preguntar por ' + faltan[0]
    elif contexto.get('propuesta'):
        estado, siguiente = 'esperando_confirmacion', 'mostrar precio y pedir confirmación explícita'
    else:
        estado, siguiente = 'consultar', 'consultar disponibilidad antes de proponer'
    return {'objetivo': objetivo, 'pasos': pasos, 'datos_faltantes': faltan,
            'estado': estado, 'siguiente': siguiente, 'max_reintentos': MAX_REINTENTOS}

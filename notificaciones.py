"""Correos transaccionales. Un fallo de email nunca revierte una reserva."""
import html
import json
import os
import urllib.request
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr
from reservas import CAMPOS


def configurado():
    if os.environ.get('EMAIL_PROVIDER') == 'gmail':
        return bool(os.environ.get('GMAIL_USER') and os.environ.get('GMAIL_APP_PASSWORD'))
    return bool(os.environ.get('RESEND_API_KEY') and os.environ.get('EMAIL_FROM'))


def enviar_codigo(destinatario, codigo, nonce):
    if not configurado():
        return False
    texto = f'Tu código de CanchaBot es {codigo}. Vence en 10 minutos. Ingresa el código en la web de CanchaBot. Si no solicitaste este correo, ignóralo.'
    payload = {'from': os.environ['EMAIL_FROM'], 'to': [destinatario],
               'subject': 'CanchaBot · Verifica tu correo', 'text': texto,
               'html': '<div style="font-family:Arial;padding:32px;background:#f2f5f1"><h2 style="color:#123a30">Verifica tu correo en CanchaBot</h2><p>Ingresa este código en la web para completar tu registro:</p>'
                       f'<p style="font-size:36px;letter-spacing:8px;font-weight:bold;color:#167351">{codigo}</p><p>Vence en 10 minutos. Si no lo solicitaste, ignora este correo.</p></div>'}
    peticion = urllib.request.Request('https://api.resend.com/emails', data=json.dumps(payload).encode(), method='POST',
        headers={'Authorization': 'Bearer ' + os.environ['RESEND_API_KEY'], 'Content-Type': 'application/json',
                 'User-Agent': 'CanchaBot/1.0', 'Idempotency-Key': 'verificacion/' + nonce})
    try:
        with urllib.request.urlopen(peticion, timeout=8) as respuesta:
            return bool(json.loads(respuesta.read()).get('id'))
    except Exception:
        return False


def enviar(usuario, reserva, tipo):
    if not configurado():
        return {'estado': 'sin_configurar'}
    if not usuario.get('email') or not usuario.get('email_verified'):
        return {'estado': 'verificar_correo'}
    destinatario_prueba = os.environ.get('EMAIL_TEST_RECIPIENT', '')
    if os.environ.get('EMAIL_PROVIDER') != 'gmail' and destinatario_prueba and usuario['email'].lower() != destinatario_prueba.lower():
        return {'estado': 'solo_prueba'}
    confirmada = tipo == 'confirmacion'
    titulo = 'Tu cancha está reservada' if confirmada else 'Tu reserva fue cancelada'
    codigo = str(reserva.get('codigo', reserva.get('id', '')))
    cancha = CAMPOS[reserva['cancha']]['nombre']
    inicio = str(reserva['inicio'])
    fin = str(reserva['fin'])
    precio = reserva.get('precio_clp', reserva.get('precio', 0))
    texto = (f'{titulo}\n{cancha}\nFecha y hora: {inicio} — {fin}\n'
             f'Total: ${precio:,.0f} CLP\nCódigo: {codigo}\n'
             'Horario de Chile (America/Santiago).\n'
             'Gestiona tus reservas en https://canchabot.vercel.app/\n'
             'CanchaBot · Tu próximo partido, a un clic.')
    detalle = html.escape(texto).replace('\n', '<br>')
    contenido = ('<div style="background:#f4f6f3;padding:32px;font-family:Arial,sans-serif">'
                 '<div style="max-width:520px;margin:auto;background:white;border-radius:16px;overflow:hidden">'
                 '<div style="background:#123a30;padding:28px;color:#d8f777;font-size:24px;font-weight:bold">CanchaBot</div>'
                 f'<div style="padding:30px;color:#172b28;line-height:1.9">{detalle}</div></div></div>')
    if os.environ.get('EMAIL_PROVIDER') == 'gmail':
        try:
            mensaje = EmailMessage()
            mensaje['From'] = formataddr(('CanchaBot', os.environ['GMAIL_USER']))
            mensaje['To'] = usuario['email']
            mensaje['Subject'] = f'CanchaBot · {titulo} · {codigo}'
            mensaje.set_content(texto)
            mensaje.add_alternative(contenido, subtype='html')
            with smtplib.SMTP_SSL('smtp.gmail.com', 465, timeout=10, context=ssl.create_default_context()) as smtp:
                smtp.login(os.environ['GMAIL_USER'], os.environ['GMAIL_APP_PASSWORD'])
                rechazados = smtp.send_message(mensaje)
            return {'estado': 'fallido' if rechazados else 'aceptado'}
        except Exception:
            return {'estado': 'fallido'}
    payload = {'from': os.environ['EMAIL_FROM'], 'to': [usuario['email']],
               'subject': f'CanchaBot · {titulo} · {codigo}', 'html': contenido, 'text': texto}
    peticion = urllib.request.Request('https://api.resend.com/emails',
        data=json.dumps(payload).encode(), method='POST', headers={
            'Authorization': 'Bearer ' + os.environ['RESEND_API_KEY'],
            'Content-Type': 'application/json', 'User-Agent': 'CanchaBot/1.0',
            'Idempotency-Key': f'reserva/{codigo}/{tipo}'})
    try:
        with urllib.request.urlopen(peticion, timeout=8) as respuesta:
            datos = json.loads(respuesta.read())
        return {'estado': 'aceptado' if datos.get('id') else 'fallido'}
    except Exception:
        # No filtrar claves, direcciones ni cuerpos de error del proveedor.
        return {'estado': 'fallido'}

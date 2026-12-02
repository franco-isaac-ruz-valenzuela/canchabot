"""Carga configuración local sin mostrar secretos."""
import os
from pathlib import Path

BASE = Path(__file__).parent


def cargar():
    if os.environ.get('VERCEL') or os.environ.get('K_SERVICE'):
        return
    archivo = BASE / '.env'
    if archivo.exists():
        for linea in archivo.read_text(encoding='utf-8-sig').splitlines():
            if '=' in linea and not linea.lstrip().startswith('#'):
                clave, valor = linea.split('=', 1)
                if clave.strip() in {'OBSERVABILIDAD_ACTIVA', 'OBSERVABILIDAD_ARCHIVO', 'OPENAI_API_KEY', 'OPENAI_MODEL', 'GROQ_API_KEY', 'GROQ_MODEL', 'LLM_PROVIDER', 'DB_BACKEND',
                                     'FIREBASE_PROJECT_ID', 'GOOGLE_APPLICATION_CREDENTIALS',
                                     'FIREBASE_API_KEY', 'FIREBASE_AUTH_DOMAIN', 'FIREBASE_APP_ID',
                                     'AUTH_MODE', 'ALLOWED_ORIGINS', 'PUBLIC_BASE_URL', 'WEBPAY_TEST_ENABLED', 'RESEND_API_KEY', 'EMAIL_FROM', 'EMAIL_OTP_SECRET', 'EMAIL_TEST_RECIPIENT', 'EMAIL_PROVIDER', 'GMAIL_USER', 'GMAIL_APP_PASSWORD'}:
                    os.environ[clave.strip()] = valor.strip().strip('"').strip("'")
    # El formulario de renovación guarda la clave sin modificar el resto del entorno.
    local = BASE / '.env.local'
    if local.exists():
        for linea in local.read_text(encoding='utf-8-sig').splitlines():
            if '=' in linea and not linea.lstrip().startswith('#'):
                clave, valor = linea.split('=', 1)
                if clave.strip() in {'GROQ_API_KEY', 'LLM_PROVIDER'}:
                    os.environ[clave.strip()] = valor.strip().strip('"').strip("'")


def proveedor_llm():
    proveedor = os.environ.get('LLM_PROVIDER', 'openai').lower()
    if proveedor not in {'openai', 'groq'}:
        raise ValueError('LLM_PROVIDER debe ser openai o groq')
    return proveedor


def llm_configurado():
    return bool(os.environ.get('GROQ_API_KEY' if proveedor_llm() == 'groq' else 'OPENAI_API_KEY'))


def crear_servicio():
    cargar()
    if os.environ.get('DB_BACKEND', 'sqlite').lower() == 'firestore':
        from firebase_reservas import FirestoreReservas
        return FirestoreReservas()
    from reservas import Reservas
    return Reservas(BASE / 'reservas.sqlite')

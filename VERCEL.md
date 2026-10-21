# CanchaBot en Vercel

Vercel sirve el frontend y la API Flask mediante `app.py`. Firestore guarda las
reservas y la memoria; no se usa SQLite en la nube. Firebase Authentication
verifica a cada usuario. Groq, configurado con `LLM_PROVIDER=groq`, ejecuta el LLM.

El plan Hobby de Vercel está destinado al uso personal no comercial y tiene
cuotas. El plan gratuito de Groq también limita solicitudes y tokens. Para este
proyecto académico se mantienen los planes gratuitos; no activar planes de pago.

## Variables del servidor

Configurar en Vercel para producción:

- `AUTH_MODE=firebase`
- `DB_BACKEND=firestore`
- `FIREBASE_PROJECT_ID=canchabot-ea09c`
- `FIREBASE_API_KEY`, `FIREBASE_AUTH_DOMAIN`, `FIREBASE_APP_ID`: configuración pública.
- `LLM_PROVIDER=groq`, `GROQ_MODEL=openai/gpt-oss-20b`.
- `GROQ_API_KEY`: secreto del backend.
- `FIREBASE_SERVICE_ACCOUNT_JSON`: secreto JSON de una cuenta de servicio dedicada
  con permiso de datos Firestore (`roles/datastore.user`), sin permisos de propietario.
- `ALLOWED_ORIGINS`: origen exacto del dominio publicado si se utiliza un dominio
  personalizado. Los dominios oficiales de despliegue y producción que Vercel
  proporciona por variables de entorno se reconocen automáticamente.

Las credenciales personales ADC del equipo no se suben a Vercel. La cuenta de
servicio de producción debe configurarse al desplegar. Como alternativa, Vercel
admite federación OIDC con Google Cloud, evitando claves persistentes; este
prototipo incluye el adaptador para credenciales JSON almacenadas como secreto.

## Despliegue

Conectar Vercel CLI con autorización del usuario, vincular un proyecto CanchaBot
en su cuenta personal, configurar las variables y ejecutar el despliegue. Nunca
pasar valores secretos como argumentos de shell: usar entrada estándar o la
pantalla de variables protegidas de Vercel. `.vercelignore` excluye `.env`, ADC,
herramientas, bases locales y referencias. No usar `--env CLAVE=secreto`.

Después de obtener el dominio de producción, añadirlo a los dominios autorizados
de Firebase Authentication y probar registro/login, consulta, confirmación,
conflicto, cancelación y memoria después de recargar. La reserva se guarda mediante
una transacción Firestore; los límites de chat en memoria son por instancia y no
constituyen una cuota global de producción.

Estado: publicado en https://canchabot.vercel.app con Groq, Firebase Authentication
y Firestore. El filtro de alcance se ejecuta antes del agente.

Referencias: https://vercel.com/kb/guide/ship-a-flask-app-on-vercel,
https://vercel.com/docs/plans/hobby, https://console.groq.com/docs/rate-limits.

## Notificaciones

RESEND_API_KEY (secreto) y EMAIL_FROM configuran el envío transaccional.
Se envía después de confirmar/cancelar, al correo verificado del usuario.
La preferencia queda en su contexto Firestore. Un fallo de correo no revierte
la reserva. El estado aceptado indica recepción por Resend, no entrega al buzón.
Las claves de idempotencia evitan duplicados durante la ventana del proveedor.
No hay reintentos automáticos ni recordatorios programados en esta versión.
Sin dominio propio verificado, onboarding@resend.dev solo admite el correo
del titular de Resend para pruebas; otros usuarios requieren verificar dominio.

## Webpay de prueba

Esta versión incorpora Webpay Plus de integración. `WEBPAY_TEST_ENABLED=true`
habilita las opciones de pago. No requiere credenciales reales de comercio.
Dejar `PUBLIC_BASE_URL` sin definir para usar el dominio de Vercel, o configurarlo
con el origen HTTPS exacto de esta versión del backend. El retorno público
`/api/webpay/retorno` comprueba el token con Transbank antes de acreditar el pago.
Los intentos se guardan en la colección `pagos_webpay` mediante el backend.
Consultar [Webpay de prueba](docs/WEBPAY_PRUEBAS.md) para tarjetas y límites.

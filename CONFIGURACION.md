# Configuración de CanchaBot

## Estado actual

Proyecto Firebase `canchabot-ea09c`: app CanchaBot Web, Authentication con correo y contraseña habilitado y Firestore Standard `(default)` en Santiago (`southamerica-west1`). La configuración pública está en `.env` local.

El frontend permite registro, login y logout. Python verifica firma, expiración, audiencia y emisor del ID token. Cada reserva y contexto pertenece al UID autenticado. El servidor local ya usa Firestore con credenciales ADC autorizadas. Se verificaron transacciones concurrentes, aislamiento entre usuarios, memoria y cancelación contra la base real. Las reglas ya están publicadas. La clave OpenAI se guardó, pero la API devolvió credit_balance_exhausted. El usuario eligió Groq para usar su plan gratuito. Falta configurar/verificar esa clave y terminar la publicación.

## Probar localmente

Ejecuta `INICIAR.ps1` y abre http://127.0.0.1:8000. Crea tu cuenta con tu correo y contraseña. Prepara una reserva futura, revisa el precio, confirma y comprueba «Mis reservas». Recarga para recuperar contexto.

Para OpenAI, crea una clave en https://platform.openai.com/api-keys y ejecuta `configurar-openai.ps1`. La entrada está oculta y la clave queda en `.env`, excluido de Git y despliegue. No la pegues en el chat. El modelo predeterminado es `gpt-4.1-mini`, configurable con `OPENAI_MODEL`. La API puede generar cargos independientes de Firebase. Prueba «¿Qué canchas tienes?» para comprobar la conexión. Sin clave, el chat indica modo demo.

## Firestore

Para probar localmente, usa credenciales predeterminadas de Google (ADC), mediante `gcloud auth application-default login`. Requiere autorización de tu cuenta Google; no hace falta generar una clave privada de cuenta de servicio. Añade `DB_BACKEND=firestore` a `.env` y reinicia el servidor. No hay migración automática de reservas SQLite.

Colecciones: `contextos` (datos, propuestas, chat e historial serializado de LangChain), `reservas`, `agendas` (intervalos activos por cancha y día) y `eventos`. Confirmar y cancelar usan transacciones sobre la agenda para evitar solapamientos. Las reglas bloquean acceso directo desde el navegador; Python accede mediante IAM. El catálogo de canchas está definido en código.

## Alojamiento elegido: Vercel

El usuario eligió Vercel para frontend y API Flask, conservando Firebase Authentication y Firestore. El proyecto canchabot está creado y vinculado a su cuenta. La configuración y los pasos pendientes están en VERCEL.md. Firebase permanece en Spark; no se ha activado facturación de Google Cloud.

Dockerfile y firebase.json conservan una alternativa con Cloud Run que requiere Blaze. No son el despliegue seleccionado.

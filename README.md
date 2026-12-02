# CanchaBot - Evaluación Parcial 3, ISY0101

Agente para un complejo deportivo ficticio: recupera preferencias, completa datos,
consulta disponibilidad, ofrece alternativas, cotiza y registra reservas tras la
confirmación explícita del cliente. Incluye cancelación, correo opcional y Webpay Plus de prueba.
El estudiante indicó que el cambio de proyecto respecto de la EP1 fue conversado
con el profesor. Esta entrega desarrolla el caso CanchaBot.

## EP3: monitoreo y trazabilidad

La EP3 incorpora trazas de turnos, modelo y herramientas, métricas de calidad y
rendimiento, y un dashboard local con filtros y carga de JSONL nuevos. Conserva
las funcionalidades y antecedentes de la EP2 descritos más abajo.

Con el entorno instalado, abrir el dashboard sin claves ni conexión a Firestore:

```powershell
.\.venv\Scripts\python.exe dashboard_ep3.py
```

Abrir <http://127.0.0.1:8001/monitoreo/>. También se puede ejecutar `INICIAR_EP3.ps1`.
La fuente inicial es Groq real. El botón «Ejecutar con Groq» genera nuevas
mediciones con el agente y sus herramientas. Las pruebas con dobles están separadas.
Para una campaña propia, cargar su archivo JSONL con el botón del dashboard.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -v
.\.venv\Scripts\python.exe escenarios_ep3.py --modelo groq --repeticiones 2 --salida output\mi_campana_ep3
```

La carpeta de campaña debe ser nueva. El runner mide cinco escenarios y retorna
código 1 si hay comprobaciones fallidas, excepciones o trazas no persistidas.
`--modelo groq` es la opción predeterminada y usa la cuota de Groq.
`--modelo doble` ejecuta pruebas locales sin solicitudes remotas.

- [Groq real: uso, resultados y hallazgos actuales](docs/GROQ_EP3.md).
- [Arquitectura de instrumentación, esquema, fórmulas y ejecución](docs/OBSERVABILIDAD_EP3.md).
- [Hallazgos con IDs y evidencia visual](docs/HALLAZGOS_EP3.md).
- [Recomendaciones, protocolos y pruebas de seguridad](docs/recomendaciones.md).
- [Matriz EP3 y pendientes](docs/EVALUACION_EP3.md).
- [Guía de presentación individual](docs/GUIA_PRESENTACION_EP3.md).
- [Diapositivas de la campaña base](docs/presentacion_ep3.pdf) y [actualización con Groq](docs/GROQ_EP3.md).

Evidencia actual: diez ejecuciones reales con Groq en cinco escenarios, 47.400
tokens reportados y 103 métodos de prueba locales aprobados. Se conservan también
las veinte ejecuciones con doble como referencia. La conexión a Groq se corrigió
usando los certificados de confianza del sistema, con verificación TLS activa.
Falta revisar visualmente el dashboard en el equipo de presentación; la apertura
automática del navegador fue rechazada por permisos.

Las trazas vivas van a `output/observabilidad/ejecuciones.jsonl`, sin mensajes ni
identidad. `OBSERVABILIDAD_ACTIVA` y `OBSERVABILIDAD_ARCHIVO` controlan persistencia
y destino. El dashboard independiente carga `.env` al iniciar una campaña Groq. Para
un destino personalizado de trazas vivas, exportar también la variable de ruta. El monitoreo está restringido al equipo local y desactivado en nube.
No se publica telemetría operacional en la entrega.

`preparar_entrega.py` genera `output/CanchaBot_EP3.zip`, con JSONL ficticios y
material visual, sin bases, entornos ni archivos privados de configuración.
La revisión local no acredita publicación en GitHub ni envío al docente.

## Instalación y validación sin claves

Python 3.12 es la versión validada en Windows. Desde PowerShell en esta carpeta:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe escenarios_ep2.py
.\.venv\Scripts\python.exe validar_ep2.py
```

`requirements.txt` fija versiones principales. `requirements-lock.txt` conserva las
versiones transitivas del entorno Windows validado y permite replicarlo con
`pip install -r requirements-lock.txt`. En Linux usar `requirements.txt`, que
incluye Gunicorn mediante un marcador de plataforma.

Los escenarios usan SQLite temporal y un doble determinista del modelo. Ejecutan
el grafo real de LangChain y sus herramientas sin red, claves ni datos de usuarios.
`demo.py` muestra un conflicto entre propuesta y confirmación. Al terminar se
eliminan las bases temporales. El catálogo simulado está en `reservas.py` y el
esquema SQLite se crea al iniciar, por lo que no hay que entregar una base real.

## Chat real y web

Copiar `.env.example` a `.env` si no existe. Configurar `LLM_PROVIDER=groq` y
`GROQ_API_KEY`, o `LLM_PROVIDER=openai` y `OPENAI_API_KEY`. Modelos predeterminados:
`openai/gpt-oss-20b` en Groq y `gpt-4.1-mini` en OpenAI. El modelo debe admitir
llamadas a herramientas. Las claves permanecen en el servidor.

```powershell
# Usar DB_BACKEND=sqlite en .env para la consola local.
.\.venv\Scripts\python.exe agente.py --cliente alumno-demo
# Interfaz web:
.\.venv\Scripts\python.exe servidor.py
```

Abrir <http://127.0.0.1:8000>. La web configurada usa Firebase Authentication y
correo verificado. El backend verifica el token y fija la identidad fuera del
modelo. Sin clave del LLM, el chat utiliza una guía determinista identificada como
demo. El formulario permite consultar, proponer y confirmar sin LLM.

| Variables | Uso |
|---|---|
| `LLM_PROVIDER`, `GROQ_API_KEY`, `GROQ_MODEL` | Proveedor Groq |
| `OPENAI_API_KEY`, `OPENAI_MODEL` | Proveedor OpenAI |
| `DB_BACKEND=sqlite` o `firestore` | Persistencia local o remota |
| `AUTH_MODE=firebase` | Autenticación web |
| `FIREBASE_PROJECT_ID`, `FIREBASE_API_KEY`, `FIREBASE_AUTH_DOMAIN`, `FIREBASE_APP_ID` | Proyecto y configuración pública del cliente |
| `GOOGLE_APPLICATION_CREDENTIALS` | Ruta local a credenciales de Firestore |
| `FIREBASE_SERVICE_ACCOUNT_JSON` | Credencial de servidor en despliegue, como secreto |
| `ALLOWED_ORIGINS` | Orígenes adicionales autorizados, separados por coma |
| `EMAIL_PROVIDER`, `GMAIL_USER`, `GMAIL_APP_PASSWORD` | Gmail opcional |
| `RESEND_API_KEY`, `EMAIL_FROM`, `EMAIL_TEST_RECIPIENT` | Resend opcional |

Ver [CONFIGURACION.md](CONFIGURACION.md) y [VERCEL.md](VERCEL.md) para Firebase,
correo y alojamiento. Esta revisión local no acredita el estado actual de Vercel.
Los scripts `configurar-groq.ps1` y `configurar-openai.ps1` ayudan a configurar claves.

## Webpay Plus de prueba

La propuesta ofrece **Confirmar y pagar con Webpay (prueba)**. Primero se guarda
la reserva y luego se abre el formulario del sandbox oficial de Transbank.
También se puede pagar desde **Mis reservas**. El backend obtiene el importe de
la base y verifica el resultado al retornar. Solo entonces la interfaz muestra
**Pago aprobado en pruebas**. La reserva permanece guardada si el pago se rechaza
o abandona. Cancelar no ejecuta una devolución.

Este módulo solo admite integración y no cobra dinero real. Configurar
`PUBLIC_BASE_URL` con el origen HTTPS desplegado, o dejarlo sin definir para que
Vercel detecte el dominio. Localmente usa `http://127.0.0.1:8000`.
`WEBPAY_TEST_ENABLED=false` desactiva pagos nuevos.
Ver [configuración y tarjetas de prueba](docs/WEBPAY_PRUEBAS.md).

## Ejemplo de uso

1. «Prefiero la cancha Norte por la noche. Guarda esa preferencia».
2. `/salir`, volver a abrir con el mismo `--cliente` y pedir «¿Qué campo suelo agendar por la noche?».
3. «Prepara Norte para el 2026-12-10 a las 19:00 por 60 minutos» (usar fecha futura).
4. El agente consulta y propone $25.000 CLP con un token, si está libre.
5. `/confirmar TOKEN` guarda y devuelve un código. `/cancelar CODIGO` solicita `SI`.

El texto concreto depende del modelo, la disponibilidad depende de la base y los
tokens son aleatorios. En web se confirma/cancela mediante los controles de la
interfaz. La identidad de consola es simulada y debe usarse con datos ficticios.

## Arquitectura y orquestación

```mermaid
flowchart TD
    U[Cliente web o consola] --> A[Identidad, alcance y confirmación]
    A --> L[LangChain create_agent y modelo]
    L --> P[Planificar: pasos y siguiente acción]
    L <--> M[Corto plazo: checkpoint o historial web]
    P <--> S[Largo plazo: experiencias por similitud]
    L --> T[Catálogo, memoria, disponibilidad, alternativas y proponer]
    T <--> D[Reservas y contexto: SQLite o Firestore]
    S <--> D
    T --> O[Observación o error estructurado]
    O --> L
    L --> R[Propuesta al cliente]
    R --> U
    U --> C[Confirmación explícita en aplicación]
    C --> V[Revalidación transaccional y escritura]
    V --> D
    V --> N[Notificación opcional]
```

El modelo decide qué herramienta invocar y cómo responder a la observación.
`agente.py` registra herramientas tipadas y middleware. `planificacion.py` define
dependencias y siguiente acción. La aplicación fija identidad, reglas y escritura
final. El agente escribe autónomamente contexto (`memoria`), recuerdos
(`experiencias`), eventos del plan y propuestas (`proponer`). El usuario confirma
la reserva definitiva y el servicio revalida en transacción.

Las cinco canchas son Norte y Oriente ($25.000 CLP/hora, 10 jugadores), Sur,
Poniente y Central ($35.000 CLP/hora, 14 jugadores). Atención 08:00 a 23:00,
inicios cada 30 minutos, duración 60, 90 o 120 minutos. Valores ficticios.

## Memoria

- Corto plazo consola: `SqliteSaver` conserva conversación y herramientas por
  `thread_id` en `memoria.sqlite`, incluso tras reiniciar.
- Corto plazo web: historial LangChain serializado en contexto del usuario,
  acotado a 60 mensajes y aproximadamente 200 KB. El chat visible conserva 40 mensajes.
- Largo plazo: `memoria_semantica.py` persiste hasta 80 experiencias de 700
  caracteres por usuario, fuera de la ventana de chat. `experiencias` guarda
  hechos/preferencias explícitos y recupera tres recuerdos. `planificar` también busca.
- Recuperación: normaliza acentos, agrupa sinónimos en dimensiones de conceptos
  y calcula similitud coseno. Umbral 0,25. «Anular cita en campo Norte» recupera
  «Cancelar reserva en cancha Norte» sin igualdad literal.

Es semántica limitada al vocabulario declarado, sin embeddings neuronales ni
comprensión general de paráfrasis. Una consulta sin conceptos conocidos devuelve
cero coincidencias. Los recuerdos orientan la conversación: se confirma la
preferencia y se consulta disponibilidad actual antes de reutilizarla. SQLite y
Firestore comparten el contrato de contexto, pero las pruebas aquí cubren SQLite.

## Planificación y fallos

El plan prioriza recuperar antecedentes, pedir datos faltantes, consultar,
resolver conflictos y proponer antes de confirmar. El middleware transforma una
excepción en observación de validación o fallo operativo, sin detalles privados.
La política pide hasta dos reintentos y el plan se detiene si recibe `intentos >= 2`.
Ese contador depende del modelo. El middleware impone además un máximo obligatorio
de 12 llamadas a herramientas por invocación y el grafo tiene límite de 24/30
pasos en web/consola. El proveedor tiene timeout de 30 segundos y un reintento de transporte.

Los [flujos de punta a punta](docs/FLUJOS.md) muestran componentes y fallos.
La [tabla de decisiones](docs/DECISIONES.md) justifica componentes y alternativas.

## Evidencia de pruebas

```powershell
.\.venv\Scripts\python.exe -m unittest discover -v
.\.venv\Scripts\python.exe validar_ep2.py
.\.venv\Scripts\python.exe escenarios_ep2.py --salida docs\evidencias\escenarios.json
# Opcional: proveedor remoto, puede consumir API.
.\.venv\Scripts\python.exe comprobar_llm.py
```

El runner guarda salida real y versiones en [docs/evidencias/](docs/evidencias/).
Se cubren reglas, identidad, solapamientos, concurrencia, cancelación, correo,
checkpoint tras reinicio, similitud entre sesiones y cuatro ramas del grafo.
El total incluye métodos de API heredados por varias clases y no equivale al
mismo número de casos de negocio distintos.

| Escenario | Resultado esperado |
|---|---|
| Libre | Consultar y proponer. Guardar solo tras confirmación de la aplicación |
| Ocupado | Ofrecer alternativas y esperar elección, sin reserva del alumno |
| Datos insuficientes | Pedir fecha antes de consultar o proponer |
| Herramienta falla | Recibir error estructurado, informar problema y no inventar éxito |

Los escenarios usan un doble determinista que decide según resultados reales:
prueban orquestación, no razonamiento de un LLM comercial. `comprobar_llm.py`
verifica un turno remoto con datos ficticios, memoria y propuesta, sin confirmar
reservas ni enviar correos. `llm_real.json` registra éxito o fallo y alcance.

## Entrega y presentación

- [Matriz de evaluación y pendientes](docs/EVALUACION_EP2.md).
- [Guía de demostración y preguntas](docs/GUIA_PRESENTACION.md).
- [Diapositivas PDF](docs/presentacion_ep2.pdf).

La pauta asigna 20% al repositorio y 80% a la presentación individual. La fecha
la informa AVA. Publicación en GitHub y envío del enlace a AVA/correo del docente
permanecen pendientes hasta realizarlos. `preparar_entrega.py` genera un ZIP
con archivos permitidos, sin bases reales, credenciales ni entornos locales.

## Límites

La búsqueda por conceptos puede recuperar recuerdos poco útiles y depende de un
vocabulario pequeño. No hay resúmenes automáticos ni borrado individual de
recuerdos. El modelo puede omitir pasos recomendados: identidad, reglas y
confirmación final se validan en código. El límite web de mensajes es por
instancia. Esta revisión no valida Firestore remoto, entrega de correo ni estado
de Vercel. No hay cobros reales, devoluciones automáticas, WhatsApp ni datos de una organización real.

## Referencias y versiones

LangChain 1.4.5, langchain-core 1.6.10, LangGraph 1.2.15, langchain-openai 1.7.1,
langchain-groq 1.1.3, checkpoint-sqlite 3.1.2, Flask 3.1.3 y firebase-admin 7.7.0.

- [Agentes LangChain](https://docs.langchain.com/oss/python/langchain/agents).
- [Memoria de corto plazo](https://docs.langchain.com/oss/python/langchain/short-term-memory).
- [Memoria de largo plazo](https://docs.langchain.com/oss/python/langchain/long-term-memory).
- [Herramientas en Groq](https://console.groq.com/docs/tool-use).
- [Modelos OpenAI](https://platform.openai.com/docs/models).
- [Transacciones SQLite](https://www.sqlite.org/lang_transaction.html).
- [Transacciones Firestore](https://firebase.google.com/docs/firestore/manage-data/transactions).
- Pauta del estudiante `EP2_ISY0101_Estudiante.pdf`, ISY0101, indicadores IE1 a IE10.
## Organización del proyecto

`frontend/`: interfaz; `docs/`: documentación y evidencias; `output/`: entregables,
previsualizaciones y archivo local; archivos Python de la raíz: aplicación y pruebas.
Las capturas antiguas y materiales temporales se conservan en
`output/archivo-local/`, fuera de la entrega ZIP y del despliegue.
Las carpetas `.venv`, `.tools`, `.gcloud` y `.vercel` son herramientas/configuración
locales; no son basura y no deben eliminarse para una limpieza visual.

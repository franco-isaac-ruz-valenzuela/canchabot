# Observabilidad EP3

Actualización: [Groq real, campaña completada y uso del botón de ejecución](GROQ_EP3.md).
La fuente inicial del dashboard es ahora Groq y el runner usa `--modelo groq` por defecto.

CanchaBot conserva su agente de la EP2. Esta etapa mide sus turnos y herramientas,
exporta las trazas y permite analizarlas en un dashboard local.

## Ejecución reproducible

Python 3.12 y las dependencias del README. No se agregan dependencias para el dashboard.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -v
# La carpeta de salida debe ser nueva: el runner no sobrescribe campañas.
.\.venv\Scripts\python.exe escenarios_ep3.py --modelo doble --repeticiones 4 --salida output\campana_ep3
.\.venv\Scripts\python.exe dashboard_ep3.py
```

Abrir `http://127.0.0.1:8001/monitoreo/`. La fuente inicial muestra la última campaña Groq. Las evidencias con doble
se eligen en el selector, y una campaña de consola se carga mediante su JSONL. Para analizar esa campaña, cargar
`output/campana_ep3/ejecuciones.jsonl`. Elegir «Groq · agente real» para
examinar la evidencia remota conservada. También existe `/monitoreo/` en `servidor.py`.

Para nuevas mediciones remotas, con una clave configurada:

```powershell
.\.venv\Scripts\python.exe escenarios_ep3.py --modelo real --repeticiones 2 --salida output\campana_real_ep3
```

Esta ejecución usa el proveedor y puede consumir su cuota. No confirma reservas
del alumno ni envía correo o pagos. La preparación del escenario ocupado confirma
una reserva ficticia de otro cliente en SQLite temporal. El runner normal sigue
con la campaña aunque haya errores, los registra y retorna código 1 si algún caso
falla. El primer ensayo remoto se detuvo por un error de conexión. Se conserva en
`real/historico/`; la última campaña Groq completó los cinco escenarios.

## Arquitectura e instrumentación

```mermaid
flowchart TD
    E[Turno web, consola o escenario] --> T[Contexto de traza con ID aleatorio]
    T --> A[Clasificador de alcance y agente LangChain]
    A --> M[Middleware: duración y tokens del modelo]
    M --> H[Middleware: duración y estado de herramientas]
    H --> R[Validaciones y SQLite o Firestore existentes]
    T --> F[Cierre: latencia, CPU y error final]
    F --> J[Una línea JSONL por ejecución]
    J --> D[Dashboard Flask local]
    D --> C[Comparación y detalle de eventos]
    I[JSONL nuevo del docente] --> D
```

`observabilidad.py` usa `ContextVar` para aislar turnos. Los eventos del grafo
comparten la traza propagada por LangGraph. `observabilidad_llm.py` mide modelo y
herramientas mediante middleware y recoge el consumo del clasificador mediante un
callback. La captura ocurre alrededor de la llamada real, incluso cuando falla.
Un fallo de herramienta convertido en observación sigue siendo un evento fallido.

`servidor.responder_chat` instrumenta el turno web, incluidas sus rutas guiadas y
de contingencia. La consola instrumenta su turno. Una llamada directa a `construir`
desde otro script debe envolverse en `trazar()` para conservar una traza.

## Formato JSONL, versión 1

| Campo | Significado |
|---|---|
| `version` | Versión entera del contrato: 1 |
| `trace_id` | ID aleatorio de ejecución, 32 caracteres hexadecimales |
| `fecha` | Inicio en ISO 8601 con zona horaria, UTC |
| `escenario`, `caso` | Etiquetas técnicas del escenario y entrada de prueba |
| `modo`, `modelo` | Doble, LLM real, guiado o contingencia; modelo utilizado |
| `estado`, `error_tipo` | Resultado del turno y clase de excepción si terminó con error |
| `duracion_ms` | Tiempo transcurrido medido con `perf_counter` |
| `cpu_proceso_ms` | Diferencia de `process_time` del proceso completo |
| `eventos` | Pasos de modelo, herramienta o sistema en orden de inicio |
| `eventos[].span_id` | ID del paso dentro de la ejecución |
| `eventos[].tipo`, `nombre` | Componente medido, sin contenido del usuario |
| `eventos[].inicio_ms`, `duracion_ms` | Inicio relativo al turno y tiempo transcurrido |
| `eventos[].estado`, `error_tipo` | Estado del paso y clase de error sin su mensaje |
| `eventos[].tokens` | Entrada, salida y total reportados, o `null` |
| `tokens` | Suma del turno si todas las llamadas reportan consumo, o `null` |
| `llamadas_modelo`, `errores_eventos` | Contadores de llamadas y pasos fallidos |
| `evaluacion` | Comprobaciones booleanas de calidad; `null` en turnos no anotados |
| `firma` | Hash de herramientas/estados, comprobaciones y estado final |
| `persistida` | Resultado de la escritura local, disponible en el objeto de ejecución |

El importador valida tiempos finitos y no negativos, estados, tokens, versión e
IDs únicos. Reconstruye contadores, firma y tokens a partir de los eventos, en vez
de confiar en totales importados. Descarta campos adicionales. Máximos: 5 MB,
2000 trazas y 150 eventos por traza. Rechaza el archivo completo si una línea falla.
El docente puede usar el mismo esquema sin etiquetas de evaluación: los tiempos y
errores siguen disponibles y la precisión queda como «Sin dato».

## Métricas y denominadores

| Métrica | Cálculo y alcance |
|---|---|
| Precisión por reglas | Turnos con todas las comprobaciones verdaderas / turnos evaluados × 100. Corrección funcional, no calidad lingüística |
| Consistencia | Frecuencia de la firma más común por grupo, sumada / total de repeticiones × 100. Agrupa escenario, caso, modo y modelo. Excluye grupos de una sola ejecución |
| Error de ejecución | Turnos que terminan con excepción / turnos × 100 |
| Error de eventos | Pasos fallidos / pasos registrados × 100 |
| Latencia media y p95 | Media y rango más cercano `ceil(0,95 × n)` de las duraciones de turno |
| Tokens conocidos y cobertura | Suma de los consumos reportados y porcentaje de turnos con consumo conocido |
| CPU del proceso | Media de diferencias de `process_time`, en ms. No atribuible a un turno con concurrencia |

Un fallo de herramienta esperado puede conservar precisión correcta si el agente
no inventa éxito y no guarda una reserva. Una respuesta siempre incorrecta puede
ser consistente: las métricas se interpretan juntas. Los fallos finales de los
escenarios se evalúan como incorrectos, no se excluyen de la precisión.

El doble declara cero tokens de proveedor porque no hace solicitudes remotas.
Un LLM sin metadatos, o una llamada fallida sin consumo reportado, usa `null`.
No se inventa consumo ni se estima costo con precios no verificados.

## Escenarios y variabilidad

1. Libre: datos completos, consulta y propuesta de Norte por $25.000, sin confirmación.
2. Ocupado: otra reserva ficticia bloquea el intervalo; se esperan alternativas.
3. Datos insuficientes: falta información; no se consulta disponibilidad ni se propone.
4. Fallo de herramienta: se inyecta `ConnectionError` al consultar. Debe contenerse.
5. Herramienta lenta: cada consulta interna añade 40 ms reales. La propuesta consulta
   otra vez, por lo que el retardo puede aparecer en varios pasos.

Cada ejecución usa una base temporal independiente y una fecha a tres días del
momento de ejecución. Cuatro repeticiones por caso permiten medir consistencia.
El doble decide según resultados de herramientas, con grafo y SQLite reales.

## Privacidad, conservación y límites operativos

Las trazas generadas no incluyen UID, correo, texto, argumentos ni resultados de
herramientas. Sus etiquetas las fija el código, nunca el usuario. Los errores solo
conservan su clase. Esto reduce datos de telemetría, pero la base operacional del
bot sí conserva reservas, preferencias e historial y requiere una política propia.

`OBSERVABILIDAD_ACTIVA` controla la persistencia. Por defecto está activa en local
y desactivada en Vercel/Cloud Run. `OBSERVABILIDAD_ARCHIVO` cambia el archivo local;
la ruta predeterminada es `output/observabilidad/ejecuciones.jsonl`.
Las variables se pueden poner en `.env` o en el entorno. El dashboard independiente carga configuración al ejecutar una campaña Groq.
Para una ruta personalizada de trazas vivas, exportarla también en su proceso.

El archivo vivo rota a 10 MB y conserva un archivo anterior, aproximadamente 20 MB
en total. No hay TTL por fecha. La vista viva carga hasta 2000 trazas recientes y
5 MB. Archivar evidencias ficticias y eliminar registros locales al terminar el
taller es una tarea del responsable. Una campaña compartida debe revisarse antes.

El dashboard solo admite direcciones de conexión y hosts locales. En nube responde
404. Bloquea orígenes ajenos, rebinding mediante host no local y enmarcado. Importa
en memoria y no guarda el archivo recibido. Usa `textContent` para mostrar etiquetas
y una CSP sin scripts externos. No hay acceso de monitoreo para usuarios remotos.

La escritura usa bloqueo entre hilos y append local. No coordina rotación entre
procesos. Para varias instancias se requiere un colector centralizado, acceso de
administrador y una política de retención. Si falla el disco, el turno continúa y
el objeto de traza informa `persistida=false`; el fallo no se oculta al runner.

## Evidencias y referencias

- [Hallazgos con IDs](HALLAZGOS_EP3.md), [recomendaciones y seguridad](recomendaciones.md).
- [Matriz de evaluación](EVALUACION_EP3.md), [guía de presentación](GUIA_PRESENTACION_EP3.md).
- `evidencias/ep3/ejecuciones.jsonl`, `resumen.json`, `pruebas.json`, `pruebas.txt`.
- `evidencias/ep3/real/`: ensayo remoto conservado sin sustituirlo por un doble.
- Python 3.12: [time](https://docs.python.org/3.12/library/time.html), [contextvars](https://docs.python.org/3.12/library/contextvars.html).
- Flask 3.1.3: [documentación](https://flask.palletsprojects.com/en/stable/).
- LangChain 1.4.5: [middleware](https://docs.langchain.com/oss/python/langchain/middleware/overview).
- langchain-core 1.6.10: [AIMessage y usage_metadata](https://reference.langchain.com/python/langchain-core/messages/ai/AIMessage).
- LangGraph 1.2.15 y adaptadores: versiones fijadas en `requirements.txt` y `requirements-lock.txt`.

# Auditoría EP2 — 21 de octubre de 2026

## Dictamen

La implementación cubre gran parte de los requisitos, pero todavía no corresponde declarar cumplimiento completo ni garantizar una nota. La brecha principal es demostrar el agente con un LLM real, sin confundirlo con el recorrido guiado por código. La entrega evaluable es GitHub, no únicamente la web desplegada.

Fuente: `C:/Users/franc/Downloads/EP2_ISY0101_Estudiante.pdf`, páginas 2–3 (entregables), 5–7 (IE1–IE10) y 8 (presentación). El cambio de caso desde EP1 fue conversado con el profesor según lo informado por el estudiante; esta revisión no verifica esa conversación.

## Matriz de requisitos

| Indicador | Estado de la revisión | Evidencia y brecha |
|---|---|---|
| IE1 — Herramientas y decisiones autónomas | Implementado; demostración real pendiente | `agente.py` registra catálogo, disponibilidad, alternativas, memoria, experiencias, planificación y propuesta. Consulta y escritura existen. La última ejecución completa registrada con Groq terminó en RateLimitError; el flujo guiado no demuestra elección autónoma del modelo. |
| IE2 — Framework y reproducibilidad | Base cubierta | LangChain/LangGraph, versiones fijadas, requirements-lock, README y .env.example. Despliegues construidos y suite local funcional. No se repitió una instalación desde cero en un equipo limpio en esta auditoría. |
| IE3 — Memoria corta | Cubierto con pruebas locales | Checkpoint de consola, historial web y contexto persistido; pruebas de reapertura y aislamiento. Falta mostrar continuidad de varios turnos de IA real durante el ensayo. |
| IE4 — Recuperación semántica larga | Implementado con alcance limitado; integración en demo pendiente | `memoria_semantica.py` usa vectores de conceptos/sinónimos y coseno. `experiencias` y `planificar` recuperan recuerdos. La pauta admite historial por similitud: no obliga a una base vectorial externa. No equivale a comprensión semántica general. La ruta guiada no utiliza estas herramientas para decidir. |
| IE5 — Planificación explícita | Base cubierta, mejora identificada | `planificacion.py` define pasos, datos faltantes, conflicto, error y detención. Middleware impone 12 herramientas por invocación; el contador de dos reintentos depende de lo que informe el modelo. |
| IE6 — Escenarios adaptativos | Escenarios cubiertos; autonomía real pendiente | Cuatro escenarios reproducibles: libre, ocupado, datos insuficientes y fallo de herramienta. Usan grafo, herramientas y SQLite reales con un doble del modelo; no acreditan por sí solos el razonamiento de Groq. |
| IE7 — Arquitectura, README y GitHub | Parcial por desactualización | Existen README y diagrama Mermaid. El diagrama no muestra las nuevas rutas de navegación, reserva guiada y contingencia por cuota. GitHub existe, pero faltan cambios locales recientes. |
| IE8 — Justificación de componentes | Casi cubierto | Tabla de decisiones con alternativas para framework, memoria, persistencia, autenticación, límites y Webpay. Agregar justificación del modo guiado, cuándo se activa y cómo se distingue del agente. |
| IE9 — Flujos y evidencias | Cubierto en pruebas locales; documentación parcial | Registros de tests, cuatro escenarios y Webpay sandbox. `FLUJOS.md` no refleja todavía el cargo de cancelación ni el recorrido guiado. No afirmar validación remota integral de Firestore basándose en pruebas SQLite. |
| IE10 — Precisión técnica | Parcial por inconsistencias actuales | Documentación distingue dobles y búsqueda semántica limitada, lo que es correcto. Hay frases antiguas sobre GitHub pendiente y confirmación, y las diapositivas dicen 55 pruebas frente al registro posterior de 86. |

Cada indicador del repositorio pesa 10% dentro del encargo. Los estados anteriores son un diagnóstico técnico, no puntuaciones del docente.

## Hallazgos prioritarios

1. **La demostración no puede consistir solo en botones.** `servidor.py` activa `reserva_guiada=True` al comenzar a reservar y las consultas posteriores pueden ir a `conversar_guiado` sin pasar por LangChain. Esa ruta no ejecuta recuperación semántica ni planificación del agente. El indicador persiste en el contexto y no hay un control explícito para volver al agente en esa conversación. Para el ensayo, separar de forma visible el agente y el flujo guiado, o usar la consola del agente con un cliente ficticio nuevo.
2. **La clave válida no garantiza una tarea completa.** Una solicitud breve a Groq respondió durante la configuración, pero `docs/evidencias/llm_real.json` registra RateLimitError en la prueba completa. Antes de presentar, lograr una ejecución real con herramientas, consulta, propuesta y recuperación de memoria, y conservar su evidencia. Una respuesta breve no sustituye esa prueba.
3. **GitHub no contiene la última versión.** Se consultó el remoto mediante `git fetch origin`. `main` y `origin/main` apuntan a `4316f63`; hay cambios sin commit y archivos nuevos sin seguimiento (por ejemplo `navegacion.py`, `test_cancelaciones.py`, `test_consultas.py`, `test_navegacion.py`). El PDF de diapositivas ya está en GitHub. Los cambios desplegados en Vercel no se publican automáticamente en GitHub.
4. **Actualizar documentación y diapositivas.** Corregir la matriz antigua que dice que no existe remoto, describir las rutas reales, la nueva política de cancelación y el comportamiento de Webpay: primero registra la reserva y luego inicia el pago; abandonar el pago no libera automáticamente el horario. La diapositiva 8 conserva un conteo histórico de 55 pruebas.
5. **Ensayar la parte individual.** La presentación vale 80% de la evaluación; repositorio, 20%. En la presentación se evalúan diseño (20%), tarea nueva en vivo (25%), cinco preguntas (35%) y comunicación (20%). El alumno debe resolver o explicar el fallo con código/registros y proponer una corrección sin apoyo externo. No es posible certificar ese dominio revisando archivos.

## Aspectos formales

- Repositorio existente: https://github.com/franco-isaac-ruz-valenzuela/canchabot . Acceso efectivo del profesor: no verificado.
- PDF de presentación presente en `docs/presentacion_ep2.pdf` y en la rama remota revisada.
- Datos simulados: catálogo y esquema generados por el código, escenarios temporales.
- `.env` y `.env.local` no aparecen entre archivos seguidos por Git. Esto no constituye una auditoría completa de secretos de todo el historial.
- Plazo en AVA, envío del enlace a AVA/correo y datos de integrantes: no verificados. No se realizaron envíos.
- El cambio respecto de EP1 ya fue conversado por el estudiante con el profesor; no se solicita repetir esa autorización.

## Criterio para cerrar la revisión

Una prueba completa exitosa del agente real; recuperación demostrada entre sesiones; documentación coherente con el flujo actual; versión final subida a GitHub y accesible al profesor; diapositivas actualizadas; ensayo de una tarea nueva y de las cinco preguntas. La apariencia del sitio y Webpay son mejoras del caso, pero no sustituyen esos criterios.

Esta auditoría no modifica el comportamiento del sistema ni publica cambios en GitHub.

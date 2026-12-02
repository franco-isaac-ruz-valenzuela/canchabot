# Recomendaciones, seguridad y uso responsable

**Actualización Groq:** la campaña remota ya se completó. Ver [resultados actuales, trazas y recomendaciones](GROQ_EP3.md). Los resultados del doble y el error de conexión descritos abajo son antecedentes.

## Mejoras propuestas a partir de evidencia

Estas propuestas no se presentan como mejoras de rendimiento ya implementadas.
Los IDs y las mediciones se desarrollan en [HALLAZGOS_EP3.md](HALLAZGOS_EP3.md).

| Prioridad / propuesta | Evidencia | Métrica esperada y validación |
|---|---|---|
| Alta: diagnosticar conectividad y completar campaña remota | H5, `91c85f650875432a88ccafb452ec08f7`, `APIConnectionError`, 4142,9 ms y tokens desconocidos | Reducir error final y aumentar cobertura de tokens. Repetir al menos tres escenarios, conservar errores y éxitos. No cambiar claves ni contratar planes como supuesto remedio |
| Alta: alertar por errores contenidos, con umbral basado en una línea base real | H1, `62fbcd1e93ce48e29d9ffb687df3f2af`, evento fallido con turno final correcto | Medir error de eventos y tiempo de recuperación. Comparar campañas sin inyección y con falla; evitar que una alerta confunda una prueba deliberada con una incidencia |
| Media: reducir consultas repetidas al buscar alternativas | H3, `16d9c298fb6a4d37bf027d99cdcec0f7`, alternativas 117,922 ms | Reducir latencia media/p95 del caso ocupado y accesos a almacenamiento. Consultar intervalos por lote y volver a medir los mismos casos |
| Media: reutilizar información de lectura durante una propuesta, con caducidad breve | H2, `9e001492350d44deac401b793a768fee`, consulta 53,1 ms y propuesta 120,535 ms | Reducir latencia de propuestas y lecturas. Mantener la comprobación transaccional al confirmar; probar conflicto entre propuesta y confirmación |
| Media: centralizar telemetría y cuotas antes de escalar instancias | El archivo y su bloqueo son locales; `_turnos` limita mensajes en memoria por instancia | Medir pérdidas de trazas y rechazo por cuota bajo concurrencia. Implementar colector con control de acceso, TTL y límites distribuidos antes de exponer monitoreo remoto |
| Media: ampliar conjunto de evaluación y anotar consultas reales ficticias | H4 y los 20 resultados del doble. El 100% depende del guion | Medir precisión por reglas en variantes, consistencia del LLM y tokens por resultado correcto. Separar conjunto de desarrollo y evaluación, sin elegir solo respuestas favorables |

No se prometen porcentajes de mejora sin un ensayo antes/después. Batching y
menos invocaciones pueden reducir trabajo y recursos, pero hay que medirlo con la
misma mezcla de casos. Una caché nunca acredita por sí sola disponibilidad actual.

## Protecciones integradas y pruebas

| Riesgo | Protección en código | Evidencia verificable |
|---|---|---|
| Suplantación o acceso a reservas ajenas | Token Firebase verificado en backend e identidad fijada fuera del modelo | `test_api.PruebasIdentidad`, `test_identidad_inyectada_y_aislamiento`, casos de Webpay |
| Escrituras no autorizadas | Confirmación fuera del LLM, validaciones y revalidación transaccional | `test_reservas`, `test_ep2`, campaña EP3 sin reservas no autorizadas |
| Datos inválidos o abuso | Tipado de herramientas, 2000 caracteres de chat, cuerpo de API limitado, 6 mensajes/minuto por instancia, 12 herramientas y límite del grafo | `test_validacion`, `test_presupuesto_tecnico_de_herramientas`. Los controles de mensajes existen, pero no se acredita una prueba de carga distribuida |
| Errores con secretos | Middleware de fallos y telemetría sin mensajes de excepción | `test_excepcion_omite_mensaje_privado_y_conserva_tipo`, pruebas de cuota y correo privado |
| Exposición de telemetría | Sin texto/UID/correo/argumentos/resultados, dashboard solo local, apagado en nube | `test_local_accede_y_remoto_nube_no`, lectura del contrato y traza de fallo |
| Importación maliciosa y acceso desde otro sitio | Esquema, máximo 5 MB/2000 trazas, tiempos finitos, IDs únicos, host local, origen y CSP | `test_importacion_rechaza_nan_duplicados_y_esquema_incorrecto`, `test_rechaza_origen_ajeno_archivo_invalido_y_exceso` |
| Contenido activo en etiquetas | La interfaz crea texto con `textContent`, nunca HTML desde registros | Revisión de `frontend/monitoreo/monitoreo.js`; CSP sin script inline. Revisión visual en navegador pendiente |
| Fallo del almacenamiento de logs | El turno continúa y el objeto informa `persistida=false` | `test_fallo_de_escritura_no_interrumpe_agente` |
| Cruce de eventos concurrentes | Contexto por turno y bloqueo entre hilos | `test_trazas_concurrentes_no_mezclan_eventos` |

Resultado registrado: 98 métodos de prueba locales aprobados, cero fallos y cero
errores. Incluye métodos heredados entre clases y no representa 98 amenazas
independientes. Fuente: `evidencias/ep3/pruebas.json` y `pruebas.txt`.
Servicios externos se sustituyeron por dobles. La prueba remota independiente
falló por conexión. No se certifican Firestore remoto, entrega de correo ni carga.

## Criterios éticos, normativos y de privacidad

El proyecto utiliza una organización y datos ficticios. Declara cuándo funciona
sin LLM, evita fingir pagos reales y exige consentimiento operativo para confirmar
reservas. La corrección se contrasta con resultados del servicio; una respuesta
convincente por sí sola no demuestra éxito. Los recuerdos históricos son contexto,
no instrucciones ni una fuente de disponibilidad actual.

El diseño de telemetría aplica minimización y finalidad: medir funcionamiento sin
copiar conversaciones o identidades. La base operacional sí conserva información
de usuarios. Antes de producción, definir responsable, base de tratamiento,
información al titular, retención y eliminación, ejercicio de derechos y revisión
de los proveedores que reciben datos. La rotación por tamaño no sustituye una
política de conservación temporal ni un procedimiento para eliminar cuentas.

Referencias normativas para esa revisión: [Ley 19.628](https://www.bcn.cl/leychile/navegar?idNorma=141599)
y [Ley 21.719](https://www.bcn.cl/leychile/navegar?idNorma=1209272), textos oficiales
de la Biblioteca del Congreso Nacional consultados el 1 de diciembre de 2026.
Debe comprobarse la versión y vigencia aplicable al momento de desplegar. Estos
criterios orientan el diseño académico y no acreditan cumplimiento integral.

No se publican logs operacionales. Se entregan evidencias ficticias revisadas.
El dashboard no amplía el acceso de usuarios ni se habilita públicamente en nube.
La capa de Firestore mantiene el bloqueo de acceso directo del navegador.

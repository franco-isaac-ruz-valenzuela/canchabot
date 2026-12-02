# Hallazgos de ejecución EP3

**Actualización Groq:** la campaña remota ya se completó. Ver [resultados actuales, trazas y recomendaciones](GROQ_EP3.md). Los resultados del doble y el error de conexión descritos abajo son antecedentes.

Campaña local del 30 de noviembre de 2026: 20 ejecuciones, cinco escenarios y cuatro
repeticiones por caso. Fuente: `evidencias/ep3/ejecuciones.jsonl` y `resumen.json`.
El grafo, las herramientas y SQLite se ejecutaron realmente. El modelo es un doble
determinista, por lo que estos resultados no miden razonamiento de un LLM comercial.
Las duraciones son observadas, no valores prefijados.

| Escenario | n | Precisión por reglas | Consistencia | Latencia media ms | p95 ms | Error de eventos |
|---|---:|---:|---:|---:|---:|---:|
| Libre | 4 | 100% | 100% | 115,78 | 146,51 | 0% |
| Ocupado | 4 | 100% | 100% | 165,89 | 172,99 | 0% |
| Datos insuficientes | 4 | 100% | 100% | 39,69 | 43,65 | 0% |
| Fallo de herramienta | 4 | 100% | 100% | 90,37 | 191,56 | 20% |
| Herramienta lenta | 4 | 100% | 100% | 305,25 | 373,71 | 0% |

En la campaña completa: 0% de error final y 3,45% de error en eventos. No se
consumieron tokens remotos. La precisión del doble está condicionada por sus
ramas programadas y por las comprobaciones elegidas. No equivale a 100% de
precisión del producto en consultas abiertas.

## H1. El fallo de herramienta se contiene

Traza `62fbcd1e93ce48e29d9ffb687df3f2af`, escenario `fallo_herramienta`.
`disponibilidad` termina con `ErrorHerramienta` y 12,064 ms. El turno conserva
estado final `ok` y cumple las comprobaciones de no proponer ni guardar la reserva.
Se observan cuatro eventos fallidos entre 20 pasos de este escenario: 20%.
La causa es una `ConnectionError` inyectada deliberadamente. El middleware la
convierte en una observación segura para el agente.

Implicación: monitorizar solo excepciones finales ocultaría fallos operativos.
Se necesitan ambas tasas. La prueba no valida recuperación de una caída real.

## H2. Una consulta lenta también afecta la propuesta

Traza `9e001492350d44deac401b793a768fee`, escenario `herramienta_lenta`.
`disponibilidad` tarda 53,100 ms y `proponer` 120,535 ms. La propuesta vuelve a
consultar, por lo que la degradación inyectada aparece en más de un paso.
La media del escenario sube a 305,25 ms frente a 115,78 ms de libre.
La intervención añade 40 ms por consulta interna, pero el resto de la diferencia
incluye variación del equipo y del almacenamiento. No se atribuye toda la brecha
al retardo ni se extrapola a producción.

Implicación: separar consulta y propuesta en las trazas permite localizar trabajo
repetido. Cualquier optimización debe conservar la revalidación transaccional final.

## H3. Buscar alternativas concentra trabajo

Traza `16d9c298fb6a4d37bf027d99cdcec0f7`, escenario `ocupado`.
`alternativas` tarda 117,922 ms de 172,989 ms del turno, aproximadamente 68,2%.
La búsqueda consulta varias combinaciones. En este ejemplo es el paso más lento.
El escenario ocupado promedia 165,89 ms. Esta muestra sugiere revisar accesos
repetidos antes de aumentar la capacidad del servidor.

## H4. Faltan datos antes de consultar

Traza `5d44c72f13f24e8aa5e74831bd3f9eaa`, escenario `datos_insuficientes`.
Solo se ejecuta `planificar` como herramienta. No hay propuesta ni reserva.
La media del grupo es 39,69 ms. El doble respeta la necesidad de completar datos;
una campaña con usuarios y LLM real debe ampliar la variedad de ambigüedades.

## H5. La campaña remota no se completó

Traza `91c85f650875432a88ccafb452ec08f7`, del 1 de diciembre de 2026,
conservada en `evidencias/ep3/real/ejecuciones.jsonl`.
El modelo configurado `openai/gpt-oss-20b` terminó con `APIConnectionError`.
El evento de modelo duró 4132,498 ms y el turno 4142,900 ms. No hubo llamadas a
herramientas. El consumo de tokens es desconocido (`null`), con cobertura 0%.
El ensayo se detuvo al primer error, sin sustituir el proveedor por un doble.

La excepción no determina si la causa fue DNS, TLS, proxy o disponibilidad remota.
No hay base para afirmar falta de cuota a partir de esta traza. Falta una campaña
remota completa en tres o más escenarios para evaluar el LLM con datos variables.

## Evidencia visual y límites

![Comparación de latencias observadas](evidencias/ep3/comparacion_latencia.png)

![Eventos de una ejecución con herramienta lenta](evidencias/ep3/traza_lenta.png)

Son gráficos generados desde las trazas, no capturas del dashboard. Los endpoints,
el esquema, los controles de acceso y los cálculos se verifican con pruebas. La
apertura del navegador fue rechazada por permisos, por lo que la revisión visual
del dashboard queda pendiente. n=4 por escenario produce un p95 igual al máximo
del grupo. CPU de proceso, cachés y carga del equipo limitan comparaciones finas.

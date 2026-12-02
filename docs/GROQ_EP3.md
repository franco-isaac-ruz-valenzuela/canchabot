# Ejecución real con Groq

Actualización del 1 de diciembre de 2026. El dashboard abre la fuente
**Groq · agente real** y permite iniciar una campaña con el botón **Ejecutar con Groq**.
El proceso usa `ChatGroq` con el modelo configurado, actualmente
`openai/gpt-oss-20b`, servido por Groq. El nombre del modelo no indica que se esté
usando la API de OpenAI. Los dobles quedan en una fuente separada de pruebas.

## Abrir y ejecutar

Si el dashboard ya estaba abierto antes de esta actualización, detenerlo con
Ctrl+C en PowerShell y volver a ejecutarlo:

```powershell
.\.venv\Scripts\python.exe dashboard_ep3.py
```

Abrir `http://127.0.0.1:8001/monitoreo/` y recargar la página. La fuente inicial
muestra las últimas ejecuciones reales. Para una nueva evaluación, elegir un
escenario o la campaña completa, una o dos repeticiones y pulsar el botón.
La campaña completa con dos repeticiones ejecuta diez turnos y consume cuota.
Se muestran progreso y tokens reportados. Al terminar se actualizan las métricas.

La ejecución ocurre en un hilo del servidor local. Debe mantenerse PowerShell
abierto hasta que termine. Se admite una campaña simultánea por proceso; cada
intento conserva sus registros en `docs/evidencias/ep3/real/campanas/` y actualiza
la fuente principal. El archivo anterior se conserva en `real/historico/`.
Un error final detiene la campaña y conserva los resultados parciales.

Por consola, el runner usa Groq de forma predeterminada. Para conservar varias
campañas, indicar una carpeta nueva:

```powershell
.\.venv\Scripts\python.exe escenarios_ep3.py --modelo groq --repeticiones 2 --salida output\mi_campana_groq
# Únicamente para pruebas sin red:
.\.venv\Scripts\python.exe escenarios_ep3.py --modelo doble --repeticiones 4 --salida output\mi_campana_doble
```

El dashboard independiente carga las claves del servidor solo al ejecutar una
campaña. No las envía al navegador ni modifica las reservas de producción. El
runner utiliza SQLite temporal con datos ficticios y no envía correo ni pagos.

## Conexión segura

Se identificó un fallo de validación de certificados en el cliente anterior.
`agente.crear_modelo` ahora proporciona a HTTPX un contexto de
`ssl.create_default_context()`, que incluye las autoridades de confianza del
sistema. La verificación TLS se mantiene activa. No se usa `verify=False` ni se
desactivan validaciones. La conexión al catálogo de modelos y una inferencia con
Groq se comprobaron antes de ejecutar la campaña con herramientas.

## Resultados observados

Campaña `d26c33c4340e4072a744078d51e911bc`: diez turnos, cinco escenarios y dos
repeticiones por escenario. Todas las comprobaciones funcionales aprobaron.
Precisión por reglas 100%, consistencia 100%, error final 0% y error de eventos
9,52%. El fallo deliberado de disponibilidad explica los eventos fallidos.

| Escenario | Turnos | Tokens reportados | Latencia media (s) | p95 (s) |
|---|---:|---:|---:|---:|
| Libre | 2 | 10.914 | 9,03 | 15,36 |
| Ocupado | 2 | 11.542 | 25,84 | 31,79 |
| Datos insuficientes | 2 | 3.294 | 9,39 | 12,94 |
| Fallo de herramienta | 2 | 10.682 | 36,67 | 39,63 |
| Herramienta lenta | 2 | 10.968 | 29,14 | 29,35 |
| Total | 10 | 47.400 | 22,01 | 39,63 |

Cobertura de tokens: 100%. Los consumos son los que reportó Groq en las respuestas
del modelo. Incluyen cada invocación necesaria para decidir herramientas y
elaborar la respuesta. No representan un precio ni un cobro. Las duraciones
incluyen espera del cliente, red y proveedor, además de posibles reintentos del SDK.
No equivalen al tiempo de cómputo puro del modelo.

## Hallazgos con referencia a trazas

- **Consulta y propuesta reales:** `96f48746107d4ee6b3be9339fd1074a6` invoca
  `disponibilidad` y `proponer`, reporta 5453 tokens y tarda 2686,93 ms. No confirma
  una reserva del alumno.
- **Alternativas ante ocupación:** `09e4b29813d4491cac2aaba97bd8048c` consulta y
  ejecuta `alternativas`, con 5774 tokens. No genera una propuesta sin elección.
- **Datos incompletos:** `3d3cbcf842e342269adb2570cf82bb4c` reporta 1647 tokens
  sin llamar a herramientas de disponibilidad ni crear una propuesta.
- **Reintento ante fallo:** `a02ab676b8ea4841abb62ed34bf1ca8f` registra dos llamadas
  fallidas a `disponibilidad` y termina sin propuesta ni reserva. Reporta 5300
  tokens y 39,63 s. La tasa de eventos fallidos en ese escenario es 40%.
- **Variabilidad de latencia:** las dos ejecuciones libres tardan 2,69 s y 15,36 s
  con las mismas decisiones. La muestra no permite atribuir esa diferencia a una
  causa específica. Se necesita un conjunto mayor antes de fijar un SLA.

## Recomendaciones actualizadas

1. Priorizar el análisis de invocaciones y tamaño de contexto. El caso incompleto
   usa 1647 tokens por turno y el caso libre aproximadamente 5457. Evaluar un prompt
   más breve y comparar tokens por resultado correcto sin perder validaciones.
2. Mantener ambas tasas de errores: los reintentos de disponibilidad fallan aunque
   el turno se contenga correctamente. Medir si reintentar ayuda según el tipo de
   falla y cómo afecta p95 y consumo.
3. Medir más repeticiones para separar variación de red/proveedor de trabajo local.
   Con n=2, el p95 de cada escenario coincide con su máximo. No atribuir la latencia
   remota al retardo inyectado de 40 ms.

La suite actual contiene 103 métodos de prueba aprobados, incluidos cinco nuevos
para TLS, inicio de campañas, aislamiento por origen, concurrencia, historial y
tokens. La suite usa dobles y bloquea la red; esta campaña es evidencia remota
independiente. Ver `evidencias/ep3/real/pruebas_groq.txt`.

Los resultados anteriores con dobles y el primer error de conexión se conservan
como antecedentes. Esta actualización sustituye el pendiente de completar la
campaña remota. Sigue pendiente la revisión visual del dashboard en el navegador
del equipo de presentación. El permiso de apertura automática fue rechazado.

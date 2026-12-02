# Presentación individual EP3

**Actualización Groq:** la campaña remota ya se completó. Ver [resultados actuales, trazas y recomendaciones](GROQ_EP3.md). Los resultados del doble y el error de conexión descritos abajo son antecedentes.

El repositorio pesa 20% y la presentación individual 80% de esta evaluación.
Preparar el equipo antes de presentar: dependencias instaladas y el dashboard
capaz de cargar archivos nuevos. El PDF de apoyo está en `presentacion_ep3.pdf`.

## Recorrido de demostración

1. Ejecutar `dashboard_ep3.py` y abrir `/monitoreo/` en el puerto indicado.
2. Explicar qué mide cada indicador y distinguir doble, LLM real y modo guiado.
3. Comparar los cinco escenarios. Aclarar por qué un error contenido no es un turno
   interrumpido ni necesariamente una respuesta funcionalmente incorrecta.
4. Filtrar `fallo_herramienta`, abrir una traza y localizar el evento fallido.
5. Revisar `herramienta_lenta`: identificar el paso con mayor duración y su inicio.
6. Elegir el ensayo real y explicar el error de conexión y la falta de tokens.
7. Cargar un JSONL nuevo, identificar su anomalía y proponer una corrección verificable.

## Cómo interpretar una traza desconocida

Leer `modo` y `modelo` antes de interpretar resultados. Ubicar el estado final,
los eventos fallidos y el paso más lento. Relacionar la anomalía con latencia,
errores y cobertura de tokens. Una clase `APIConnectionError` no demuestra por sí
sola si falló DNS, TLS, proxy o proveedor. Proponer una comprobación para distinguir
esas causas sin exponer credenciales. Un fallo de disponibilidad contenido requiere
consultar nuevamente antes de afirmar que existe una cancha libre.

## Cinco preguntas para ensayar sin apoyo

| Pregunta | Elementos de una respuesta completa |
|---|---|
| ¿Por qué separaste precisión y consistencia? | Definir denominadores. Mostrar que repetir un error puede ser consistente |
| ¿Qué significa tokens desconocidos? | El proveedor no reportó consumo. No equivale a cero ni permite afirmar un costo |
| ¿Por qué el turno terminó bien si una herramienta falló? | Middleware convierte el fallo en observación y evita éxito inventado. Leer ambas tasas |
| ¿Qué datos podrían filtrarse y cómo lo evitas? | Telemetría sin contenido/identidad, errores sin mensajes privados, importación limitada, acceso local. Reconocer que la base operacional sí guarda datos |
| ¿Qué mejorarías primero y cómo demostrarías el resultado? | Elegir una recomendación, citar un trace_id y comparar la misma métrica/casos antes y después |

Cada integrante debe explicar cualquier parte del repositorio. Ensayar con un
registro que otra persona prepare sin revelar previamente la anomalía. No declarar
mediciones de un LLM real a partir de las pruebas con doble. Repetir la campaña
remota cuando exista conectividad y conservar tanto errores como éxitos.

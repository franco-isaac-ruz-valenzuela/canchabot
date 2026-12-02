# Interfaces de CanchaBot

## Carga JSONL desde la página principal

El menú **Monitoreo** y el acceso de Inicio permiten cargar `ejecuciones.jsonl`
directamente en la web de reservas. El lector muestra métricas, filtro de
escenario y detalle de eventos. Lee hasta 5 MB y 2000 trazas versión 1.

La lectura utiliza únicamente memoria del navegador, sin enviar el archivo al
servidor ni guardarlo en la cuenta. «Quitar archivo», recargar o cambiar de sesión
descarta los datos. Rechaza archivos inválidos e IDs duplicados y recalcula totales
y firmas de consistencia, en vez de confiar en cifras proporcionadas por el archivo.

Este apartado funciona también en la web publicada. Las rutas de acceso a los
registros vivos del equipo y a campañas Groq siguen restringidas a localhost en el
dashboard avanzado. Ambos lectores comparten las fórmulas de `frontend/metricas.js`.
`node test_lector_jsonl.cjs` verifica el lector y la paridad con la campaña real.

Actualización local del 1 de diciembre de 2026. La web de reservas y el dashboard
comparten paleta verde, superficies, espaciado y criterios de foco y legibilidad.

## Web de reservas

Se unificó `frontend/styles.css`, sustituyendo bloques duplicados. El acceso usa
una fotografía referencial ya incluida en el proyecto. El inicio, catálogo,
formularios, fichas, agenda y asistente se adaptan a pantallas estrechas.

El formulario muestra un precio **estimado** según cancha y duración. El servidor
conserva la autoridad sobre disponibilidad y precio de la propuesta. Los estados
vacíos de la agenda permiten explorar canchas. El chat muestra una indicación de
espera, y los botones informan cuando procesan una solicitud.

Se conservan los identificadores originales, la navegación, Firebase y Webpay.
Se añadieron estados accesibles a filtros y cierre de diálogos desde el fondo.
No se modificaron las reglas de reservas, el almacenamiento o los pagos.

## Dashboard

La vista prioriza métricas y trazabilidad. «Nueva evaluación» abre la configuración
de Groq. Se puede buscar una traza por ID, escenario o tipo de error y limpiar
filtros. Actualizar la misma fuente conserva los filtros disponibles.

Las duraciones mayores o iguales a un segundo se muestran en segundos. Las
menores permanecen en milisegundos. Se conserva el valor original para cálculo.
«Fallo controlado» distingue un evento fallido de un turno interrumpido y ofrece
una explicación. Los escenarios de falla inyectada incluyen contexto en el detalle.

## Comprobación y uso

- Sintaxis JavaScript comprobada en ambos archivos.
- HTML balanceado, sin IDs duplicados, con todas las referencias directas de JS.
- Conservados los 78 IDs de la web y los 21 IDs del dashboard anteriores.
- Páginas, CSS, JS y fotografías comprobados mediante los clientes de prueba Flask,
  sin solicitudes externas ni consumo adicional de Groq.
- Los cálculos siguen mostrando diez ejecuciones reales y 47.400 tokens.
- La revisión visual e interacción en navegador están pendientes: el control de
  permisos rechazó el acceso a la página. Las comprobaciones anteriores no
  sustituyen esa revisión.

Con los servidores en ejecución, recargar con Ctrl+F5 para recibir los recursos
actualizados. La web usa `servidor.py` en el puerto 8000 y el dashboard independiente
usa `dashboard_ep3.py` en el puerto 8001. Esta actualización modifica archivos del
proyecto local y no acredita un despliegue remoto actualizado.

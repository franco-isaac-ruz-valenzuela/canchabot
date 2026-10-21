# Guía de presentación individual

Usar presentacion_ep2.pdf como apoyo y reservar tiempo para una solicitud nueva
del docente. La pauta no fija minutos para la exposición.

## Preparación

Ejecutar validar_ep2.py, escenarios_ep2.py y comprobar_llm.py. Este último requiere
internet y la clave configurada. Revisar su resultado y la cuota. Usar clientes
ficticios y fechas futuras. Explicar el cambio de proyecto conversado con el profesor.

## Relato y demostración

1. Problema: solicitudes incompletas y conflictos de horarios en un complejo ficticio.
2. Arquitectura: aplicación, modelo, herramientas y persistencia. Mostrar diagrama.
3. Autonomía: el LLM consulta y escribe propuestas. Código fija identidad y reglas.
4. Memoria: checkpoint, contexto estructurado y búsqueda de experiencias por similitud.
5. Planificación: dependencias y ramas cuando falta información o falla la consulta.
6. Evidencia: mostrar registros y distinguir los dobles de un LLM real.

```powershell
.\.venv\Scripts\python.exe agente.py --cliente exposicion-ficticia
```

Guardar «Prefiero la cancha Norte por la noche». Salir y volver a abrir con el
mismo cliente. Preguntar «¿Qué campo suelo agendar en horario nocturno?».
Luego solicitar una fecha futura, consultar, proponer y confirmar con
`/confirmar TOKEN`. Mostrar reservas y cancelar con `/cancelar CODIGO` y `SI`.

El checkpoint también puede recordar la preferencia. Para demostrar específicamente
la recuperación semántica mostrar el resultado de experiencias o la prueba
test_similitud_sinonimos_entre_sesiones_y_aislamiento, que abre otra instancia.
No atribuir al buscador una respuesta obtenida solo del historial de chat.

Mostrar el fallo controlado con escenarios_ep2.py: ConnectionError simulado,
observación con estado error y cero reservas del alumno. Nunca interrumpir un
servicio real para provocar el fallo.

## Preguntas de práctica

| Pregunta | Respuesta verificable |
|---|---|
| ¿Qué hace el framework? | Bucle de modelo, llamada tipada, observación y nueva decisión |
| ¿Dónde escribe el agente? | Contexto, recuerdos, eventos y propuesta persistida |
| ¿Por qué confirma la aplicación? | Exige acción explícita y revalida dentro de una transacción |
| ¿Qué conserva el checkpoint? | Mensajes y resultados de herramientas por thread_id |
| ¿Qué aporta el largo plazo? | Recupera recuerdos persistidos por similitud fuera de la ventana de chat |
| ¿Qué mide el coseno? | Producto escalar dividido por producto de normas de vectores de conceptos |
| ¿Qué no entiende la búsqueda? | Paráfrasis fuera del vocabulario, ironía y negaciones complejas |
| ¿Qué pasa sin fecha? | El plan prioriza preguntarla antes de consultar |
| ¿Qué pasa si se ocupa el horario? | La confirmación transaccional rechaza el conflicto y pide otra propuesta |
| ¿Cómo trata fallos? | Observación estructurada, corrección o aviso y límites de ejecución |
| ¿Cómo aísla usuarios? | Identidad fuera del modelo y condiciones de propietario en base |
| ¿Qué prueba usa IA real? | La comprobación remota separada. Los escenarios usan un doble |
| ¿Qué falta para producción? | Mejor recuperación multilingüe, retención/borrado, pruebas remotas y límites distribuidos |

Si falla la demo, describir el síntoma, localizar componente y registro y proponer
una corrección. No afirmar que una reserva se guardó sin consultar la base.

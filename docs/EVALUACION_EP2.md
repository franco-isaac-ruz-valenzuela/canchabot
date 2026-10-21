# Revisión de la pauta EP2

El estudiante indicó que el cambio desde la EP1 fue conversado con el profesor.
El caso de esta entrega es CanchaBot, complejo deportivo ficticio.

| Indicador | Situación encontrada | Implementación o evidencia incorporada |
|---|---|---|
| IE1 | Herramientas de consulta y escritura ya presentes | Experiencias y observaciones verificables de herramientas |
| IE2 | Dependencias con rangos | Versiones principales fijadas y snapshot Windows |
| IE3 | Checkpoint y contexto existentes | Prueba del checkpoint con conexión cerrada y reabierta |
| IE4 | Persistencia sin búsqueda por significado | Historial por conceptos y coseno, integrado al agente y plan |
| IE5 | Lista explícita de pasos | Estados, dependencias, siguiente acción y límites |
| IE6 | Demo de conflicto | Cuatro escenarios: libre, ocupado, incompleto y herramienta fallida |
| IE7 | README con datos desactualizados | Arquitectura y flujos coherentes con el código |
| IE8 | Explicaciones dispersas | Tabla de decisiones y alternativas |
| IE9 | Suite sin resultados guardados | Runner, registros JSON y comprobación remota separada |
| IE10 | Referencias a dos canchas y sin correo | Cinco canchas, correo opcional y alcance de pruebas explícito |

La matriz no asigna nota ni garantiza la evaluación del docente. La recuperación
semántica usa un vocabulario acotado y debe explicarse con ese alcance.

## Pendientes formales

- Publicar código y docs en GitHub, público o con acceso al docente. La carpeta
  no contenía .git al iniciar y no se creó un repositorio remoto.
- Incluir las diapositivas PDF y completar los nombres si el docente los exige.
- Confirmar plazo en AVA. El PDF no indica una fecha concreta.
- Enviar enlace por AVA y al correo del docente desde la cuenta del estudiante.
- Ensayar una tarea nueva con LLM real en el equipo de presentación.

`preparar_entrega.py` genera un ZIP con archivos permitidos, sin bases ni credenciales.
El envío al docente no lo realizan estos scripts.

Ponderación: repositorio 20%, presentación individual 80%. Cada integrante debe
poder explicar cualquier parte del código, no solo la que desarrolló.

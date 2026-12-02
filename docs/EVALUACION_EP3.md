# Matriz EP3

**Actualización Groq:** la campaña remota ya se completó. Ver [resultados actuales, trazas y recomendaciones](GROQ_EP3.md). Los resultados del doble y el error de conexión descritos abajo son antecedentes.

| Indicador | Evidencia implementada | Límite o pendiente |
|---|---|---|
| IE1: precisión, consistencia y errores | Runner de cinco escenarios, comprobaciones, firmas y tasas. JSONL con cuatro repeticiones por escenario | El doble acredita corrección de orquestación. Campaña Groq completada: 10 turnos y cinco escenarios. Muestra funcional pequeña |
| IE2: latencia y recursos | Tiempos reales por turno/paso, CPU de proceso y captura de tokens reportados | La campaña Groq reportó 47.400 tokens con cobertura 100%. CPU no es atribuible con concurrencia |
| IE3: registros y trazabilidad | IDs por turno y paso, estados y errores. Hallazgos con referencias a las trazas | No se instrumenta cada consulta interna de SQLite ni cada reintento HTTP del SDK |
| IE4: patrones y anomalías | Comparaciones, campaña con latencia inyectada y análisis del fallo remoto | Muestra pequeña. No permite inferir rendimiento bajo carga |
| IE5: dashboard | Flask, filtros, tabla de comparación, selección de eventos y carga JSONL nuevo | Endpoints y cálculos verificados. Revisión visual en navegador pendiente por permiso rechazado |
| IE6: seguridad y uso responsable | Controles existentes más privacidad de trazas, acceso local, CSP y límites de importación. Pruebas documentadas | No se certifica cumplimiento legal ni producción. Falta política completa para la base operacional |
| IE7: recomendaciones | `recomendaciones.md`, cada propuesta con hallazgo, métrica y validación | Mejoras de producción propuestas, no implementadas |
| IE8: evidencia visual | Gráfico comparativo y visualización de una traza generados desde el JSONL. PDF de presentación | No son capturas del dashboard. Revisar visualmente el dashboard en el equipo de presentación |
| IE9: redacción técnica | README, contrato, cálculos, límites, hallazgos y guía individual | Completar datos de integrantes y fecha oficial en AVA según corresponda |

La ejecución local no acredita GitHub actualizado, acceso del docente, envío a AVA
o correo, ni dominio individual. El material EP2 se conserva como antecedente.
La nota depende del evaluador y de la presentación individual.

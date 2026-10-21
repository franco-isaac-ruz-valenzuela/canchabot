# Decisiones de arquitectura

| Requerimiento | Elección y justificación | Alternativa considerada |
|---|---|---|
| Decidir herramientas | LangChain create_agent gestiona modelo, llamada tipada y observación | Bucle manual exige implementar serialización y ejecución |
| Atención secuencial | Agente individual con workflow explícito de reserva | Equipo CrewAI añade coordinación sin una función requerida |
| Continuidad consola | SqliteSaver conserva mensajes y herramientas tras reiniciar | RAM pierde el turno al cerrar |
| Continuidad web | Historial serializado en contexto SQLite/Firestore | Checkpoint local en nube efímera no comparte sesiones |
| Recuperación semántica | Sinónimos, vectores de conceptos y coseno locales, sin red ni modelo adicional | Embeddings multilingües amplían paráfrasis, con descarga/modelo o servicio externo |
| Persistencia local | SQLite crea esquema y serializa confirmaciones con BEGIN IMMEDIATE | JSON dificulta concurrencia y solapamientos |
| Persistencia nube | Firestore usa agenda por cancha/día y transacción | SQLite efímero no comparte disponibilidad entre instancias |
| Identidad web | Firebase Authentication verificada por backend | Un nombre enviado por frontend permitiría suplantación |
| Confirmación | El agente escribe propuesta y la aplicación exige autorización del usuario | Dar confirmación directa al LLM permitiría guardar por interpretación ambigua |
| Fallos | Middleware devuelve observaciones estructuradas sin detalles privados | Propagar excepciones interrumpe el turno y puede revelar detalles |
| Límites | Presupuesto de 12 herramientas y máximo de pasos del grafo | Una instrucción en el prompt no impone un límite técnico |
| Interfaz | Flask y frontend estático comparten servicio con consola | Dos backends duplicarían reglas |
| Proveedor | Groq u OpenAI mediante adaptadores | Un único proveedor dificulta continuar cuando falla o agota cuota |
| Correo | Envío posterior a la transacción, opcional | Acoplarlo haría depender la reserva del correo |
| Pago de prueba | Webpay Plus REST en integración, validado desde backend y persistido por reserva | Un resultado simulado solo en frontend no comprueba el retorno del proveedor |

El buscador local se prueba con sinónimos conocidos. Para ampliar el lenguaje se
debe evaluar un modelo multilingüe con consultas reales y medir precisión de recuperación.

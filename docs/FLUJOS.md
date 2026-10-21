# Flujos de punta a punta

```mermaid
flowchart TD
    A[Aplicación fija identidad] --> B[Agente recupera contexto y experiencias]
    B --> C[Planificador enumera datos faltantes]
    C --> D{Datos completos}
    D -->|No| E[Modelo pregunta primer dato pendiente]
    E --> A
    D -->|Sí| F[Herramienta consulta disponibilidad]
    F --> G{Resultado}
    G -->|Error| H[Middleware devuelve error estructurado]
    H --> I[Modelo pide corrección o informa fallo]
    G -->|Ocupado| J[Herramienta consulta alternativas]
    J --> K[Usuario elige]
    K --> F
    G -->|Libre| L[Herramienta proponer persiste oferta]
    L --> M[Modelo informa precio y pide confirmación]
    M --> N[Usuario confirma en aplicación]
    N --> O[Servicio revalida en transacción]
    O --> P{Sigue libre}
    P -->|No| J
    P -->|Sí| Q[Servicio guarda y entrega código]
    Q --> R[Correo opcional posterior]
```

Si falla proponer, no hay confirmación automática. Si falla una respuesta del LLM
después de una confirmación, la reserva guardada permanece. Antes de repetir se
consultan reservas propias. Si falla correo, la reserva continúa activa.

## Recuperación entre sesiones

```mermaid
sequenceDiagram
    participant U as Usuario
    participant L as Modelo y LangChain
    participant M as Experiencias
    participant D as Contexto persistido
    U->>L: Prefiero reservar cancha Norte por la noche
    L->>M: Guardar preferencia explícita
    M->>D: Texto, vector y fecha por usuario
    Note over U,D: Otra sesión, fuera de la ventana de chat
    U->>L: ¿Qué campo suelo agendar en horario nocturno?
    L->>M: Buscar por similitud
    M->>D: Leer recuerdos del mismo usuario
    M-->>L: Coincidencias con coseno mayor o igual a 0,25
    L-->>U: Recordar preferencia y preguntar si desea reutilizarla
```

El historial no acredita disponibilidad vigente. Sin coincidencias se pide contexto.

## Cancelación

1. El modelo llama a mis_reservas con identidad fijada fuera de la herramienta.
2. El usuario elige el código y confirma en consola o web.
3. El servicio actualiza solo una reserva activa del propietario.
4. Devuelve si cambió el estado y envía correo opcional. Un código ajeno no cambia registros.

## Evidencia

`evidencias/escenarios.json`: grafo, herramientas y SQLite reales con modelo
determinista. `evidencias/pruebas.txt`: aserciones realmente ejecutadas.
`evidencias/llm_real.json`: resultado de la prueba remota independiente, si se ejecutó.

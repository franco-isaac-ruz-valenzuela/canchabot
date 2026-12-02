# Webpay Plus de prueba

La propuesta ofrece Confirmar y pagar con Webpay (prueba). Primero se guarda
la reserva y después se abre el formulario de Transbank. También se paga desde
Mis reservas. No hay cobros reales: el dominio y las credenciales públicas del
ambiente de integración están fijados en `webpay.py`, sin modo de producción.

## Configuración

```dotenv
WEBPAY_TEST_ENABLED=true
PUBLIC_BASE_URL=https://tu-dominio-publicado.example
```

El origen debe coincidir con el backend desplegado. En Vercel se puede omitir
PUBLIC_BASE_URL para utilizar el dominio provisto por la plataforma. En local,
el valor predeterminado es http://127.0.0.1:8000. El retorno es /api/webpay/retorno.
El navegador del cliente debe poder acceder al backend cuando vuelve de Transbank.
No se ingresan tarjetas en CanchaBot: se ingresan únicamente en Webpay.

## Tarjetas ficticias oficiales

| Resultado | Tarjeta | CVV |
|---|---|---|
| Aprobación VISA | `4051 8856 0044 6623` | `123` |
| Rechazo Mastercard | `5186 0595 5959 0568` | `123` |

Usar vencimiento futuro. Si el simulador bancario solicita RUT y clave, usar
`11.111.111-1` y `123`. Estos valores son públicos y ficticios.
Fuente: [ambiente de integración de Transbank](https://github.com/TransbankDevelopers/transbank-developers-docs/blob/master/documentacion/como_empezar/README.md#tarjetas-de-prueba).

## Flujo y verificación

```mermaid
sequenceDiagram
    participant U as Cliente
    participant A as Flask
    participant D as SQLite o Firestore
    participant W as Webpay integración
    U->>A: Confirmar reserva
    A->>D: Revalidar y guardar reserva
    U->>A: Pagar código propio
    A->>D: Leer importe y reclamar intento
    A->>W: Crear transacción
    W-->>A: Token y URL sandbox
    A->>D: Persistir intento pendiente
    A-->>U: Formulario POST a Webpay
    U->>W: Completar con tarjeta de prueba
    W-->>A: Retorno GET o POST
    A->>W: Confirmar o reconciliar estado
    W-->>A: Resultado
    A->>D: Persistir estado verificado
    A-->>U: Volver a Mis reservas
```

El backend exige coincidencia de importe, orden y sesión. Solo acredita status
AUTHORIZED con response_code entero igual a cero. No acredita un pago por los
parámetros de la URL del navegador. Los retornos de un pago ya guardado no
vuelven a confirmar. El estado público de la reserva no incluye tokens.

Abandonar consulta el estado sin confirmar. Si falla una confirmación por red,
se consulta el estado antes de permitir otro intento. Ante un resultado ambiguo
se conserva verificando y se ofrece Revisar pago de prueba. No se inicia otro
pago hasta conocer el resultado. Rechazar permite otro intento.

Un intento pendiente se reutiliza. No hay reconciliación programada: si se cierra
el navegador, se revisa desde la reserva. Esta permanece activa aunque no se pague.
Cancelar no genera un reembolso. Son límites del prototipo de integración.

## Pruebas

```powershell
.\.venv\Scripts\python.exe -m unittest test_webpay -v
.\.venv\Scripts\python.exe comprobar_webpay.py
```

La suite usa un proveedor simulado y SQLite temporal para verificar identidad,
importe, concurrencia, aprobación, rechazo, abandono, fallos de red, respuestas
alteradas y retornos repetidos. El segundo comando contacta el sandbox real y
solo crea una transacción ficticia, sin ingresar tarjetas ni autorizar un pago.
Su evidencia no acredita un pago completo. Firestore requiere validación remota.

Además, `evidencias/webpay_e2e.json` registra una ejecución completa desde navegador:
reserva ficticia, formulario oficial, tarjeta y autenticación del simulador,
retorno a Flask y estado `pagado_prueba` persistido en SQLite temporal. Se verificó
que Mis reservas muestra la aprobación y deja de ofrecer pagar esa reserva.
Este recorrido usa el sandbox y no representa un cobro real ni valida Firestore.

Fuentes: [referencia REST](https://github.com/TransbankDevelopers/transbank-developers-docs/blob/master/referencia/webpay/README.md),
[flujo oficial](https://github.com/TransbankDevelopers/transbank-developers-docs/blob/master/documentacion/webpay-plus/README.md).
## Cancelación y contacto (21 de octubre de 2026)

- Cancelar con 4 horas o más es gratis. Con menos de 4 horas, antes del inicio,
  se requiere un cargo del 20% del total, adicional al pago del partido si existe.
- El diálogo consulta el monto al servidor. El cargo se guarda por separado con
  clave `cancelacion_<codigo>` y solo cancela después de verificar AUTHORIZED,
  monto, orden, sesión y código de respuesta del proveedor.
- Rechazo o abandono mantiene la reserva activa. Un retorno repetido puede
  completar una cancelación interrumpida sin volver a confirmar el pago.
- No hay devolución automática del pago del partido. Todo sigue en integración.
- El chat permite seleccionar una reserva y abrir la confirmación. Las acciones
  finales siguen en la aplicación y requieren confirmación explícita.
- Contacto registra consultas de cuentas verificadas (Firestore en nube y SQLite
  en local). No envía mensajes a terceros ni promete respuesta inmediata.
- El pie de página incluye información propia del prototipo; no copia datos ni
  condiciones comerciales del sitio de referencia.

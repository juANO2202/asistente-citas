# Arquitectura

```
Cliente (web / WhatsApp)
        │
        ▼
  FastAPI  ──►  Agente (Claude, tool calling)
        │              │
        │              ├─ consultar_info_negocio
        │              ├─ ver_disponibilidad
        │              ├─ agendar_cita
        │              └─ derivar_a_persona
        ▼
   PostgreSQL (negocios, citas, conversaciones, usuarios, sesiones, auditoría)

Panel del negocio (Next.js) ──► FastAPI
```

## Estructura del repositorio
- `backend/`: API, agente y pruebas.
- `frontend/`: chat web y panel del negocio.
- `docs/`: documentación.
- `docker-compose.yml`: base de datos local.

## Decisiones
- **Proveedores intercambiables:** el agente usa un historial neutral y cada proveedor
  (`app/proveedores/`) lo traduce a su API. Se elige con `PROVEEDOR_IA`.
- **Desarrollo y demos:** Gemini (plan gratuito), solo con datos de prueba.
- **Producción:** Claude Haiku 5.5 por costo y velocidad; Sonnet 5.5 para casos complejos.
  Con clientes reales hay que usar un plan de pago por privacidad de datos.
- **Datos:** el agente nunca inventa precios u horarios; los obtiene siempre con herramientas.
- **Citas en la base:** la restricción única `(negocio, fecha, hora)` evita reservas dobles aunque dos clientes
  escriban a la vez. Cada operación usa una sesión corta, sin transacciones abiertas durante la llamada a la IA.
- **Conversaciones en la base:** cada turno del historial neutral es una fila de `mensajes`. Solo el turno
  original de Gemini (con sus firmas de razonamiento) se guarda aparte, en `crudo`; Claude se reconstruye
  desde el texto. Si dos peticiones escriben a la vez en una conversación, la segunda recibe 409.
- **Estados:** una cita es `por_confirmar`, `confirmada` o `cancelada`. Una conversación es `ia` o
  `derivada`; derivada significa que espera a una persona y el asistente no vuelve a responder.
- **Acceso:** el chat público no pide sesión; todo lo de `/panel` sí. Se usa una cookie de sesión opaca y
  revocable (no un JWT): cerrar sesión o desactivar una cuenta surte efecto al instante. Roles y permisos en
  `docs/roles.md`; lo que el panel cambia queda en `auditoria`.
- **Privacidad:** se guarda lo mínimo (nombre, teléfono, motivo). Sin datos clínicos.

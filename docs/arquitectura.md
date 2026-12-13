# Arquitectura

```
Cliente (web / WhatsApp)
        │
        ▼
  FastAPI  ──►  Agente (Claude, tool calling)
        │              │
        │              ├─ consultar_info_negocio
        │              ├─ ver_disponibilidad
        │              └─ agendar_cita
        ▼
   PostgreSQL (negocios, citas, conversaciones)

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
- **Privacidad:** se guarda lo mínimo (nombre, teléfono, motivo). Sin datos clínicos.

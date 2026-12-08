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
- **Modelo:** Claude Haiku 5.5 por costo y velocidad; Sonnet 5.5 para casos complejos.
- **Datos:** el agente nunca inventa precios u horarios; los obtiene siempre con herramientas.
- **Privacidad:** se guarda lo mínimo (nombre, teléfono, motivo). Sin datos clínicos.

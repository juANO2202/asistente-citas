# Asistente de citas con IA

Asistente de atención al cliente para negocios pequeños (empezando por consultorios
odontológicos). Responde consultas, muestra disponibilidad y agenda citas por chat web y,
próximamente, WhatsApp.

## Stack
- **Backend:** Python 3.13, FastAPI, agente con tool calling independiente del proveedor (Gemini y Claude), SQLAlchemy, Alembic, PostgreSQL
- **Frontend:** Next.js 16, React 19, TypeScript 7, Tailwind CSS 4
- **Infra:** Docker

## Ejecutar el backend
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\pip install -e . --group dev
copy ..\.env.example .env   # completar GEMINI_API_KEY (gratis) o ANTHROPIC_API_KEY
.\.venv\Scripts\uvicorn app.main:app --reload
```

## Pruebas
```powershell
cd backend
.\.venv\Scripts\python -m pytest
.\.venv\Scripts\python -m ruff check .
```

## Estado
- [x] Agente base con 3 herramientas (info, disponibilidad, agendar)
- [x] Capa de proveedores de IA intercambiables (`PROVEEDOR_IA=gemini|claude`)
- [ ] Chat web en el frontend
- [ ] Persistencia en PostgreSQL y multi-negocio
- [ ] RAG con la información de cada negocio
- [ ] WhatsApp Cloud API
- [ ] Panel del negocio

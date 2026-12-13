# Asistente de citas con IA

Asistente de atención al cliente para negocios pequeños (empezando por consultorios
odontológicos). Responde consultas, muestra disponibilidad y agenda citas por chat web y,
próximamente, WhatsApp.

## Stack
- **Backend:** Python 3.13, FastAPI, agente con tool calling independiente del proveedor (Gemini y Claude), SQLAlchemy, Alembic, PostgreSQL
- **Frontend:** Next.js 16, React 19, TypeScript 6, Tailwind CSS 4, lucide-react (TypeScript 7 queda pendiente: `typescript-eslint` aún no lo soporta)
- **Infra:** Docker

## Ejecutar el backend
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\pip install -e . --group dev
copy ..\.env.example .env   # completar GEMINI_API_KEY (gratis) o ANTHROPIC_API_KEY
docker compose -f ..\docker-compose.yml up -d db   # PostgreSQL
.\.venv\Scripts\alembic upgrade head              # crea las tablas
.\.venv\Scripts\uvicorn app.main:app --reload     # al arrancar carga los negocios que falten
```

## Base de datos
- Las tablas se manejan con Alembic (`backend/alembic/versions/`). Tras cambiar `app/modelos.py`:
  `alembic revision --autogenerate -m "descripcion"` y revisar el archivo generado.
- Los JSON de `backend/data/` solo siembran la base. Cambios en un JSON existente se aplican con
  `python -m app.sembrar --actualizar`.
- Una cita por negocio, día y hora: lo garantiza una restricción única en la base.
- Las conversaciones (`conversaciones` y `mensajes`) se guardan completas, con las llamadas a herramientas, y
  sobreviven a un reinicio del servidor. Los `sesion_id` los genera el servidor: uno desconocido, o de otro
  negocio, abre una conversación nueva.

## Demos por negocio
Cada negocio es un JSON en `backend/data/negocios/` (ejemplos con datos ficticios). Las demos de prospectos
reales van en `backend/data/privado/`, carpeta ignorada por git. Con ambos servidores encendidos:
- `http://localhost:3000/demo`: lista de demos
- `http://localhost:3000/demo/<slug>`: chat y agenda de un negocio (sin indexar en buscadores)

Roles y permisos: ver [`docs/roles.md`](docs/roles.md).

## Pruebas
```powershell
cd backend
.\.venv\Scripts\python -m pytest
.\.venv\Scripts\python -m ruff check .
```
Por defecto las pruebas usan SQLite en memoria. Para correrlas contra PostgreSQL, con una base aparte
(se borra en cada prueba): `$env:TEST_DATABASE_URL = "postgresql+psycopg://citas:citas@localhost:5432/citas_test"`.

## Estado
- [x] Agente base con 3 herramientas (info, disponibilidad, agendar)
- [x] Capa de proveedores de IA intercambiables (`PROVEEDOR_IA=gemini|claude`)
- [x] Landing y chat web con agenda en vivo
- [ ] Revisar la vista móvil en un dispositivo real
- [x] Persistencia en PostgreSQL: negocios y citas, con migraciones
- [x] Persistir los historiales de chat
- [ ] Estados de cita (por confirmar, confirmada, cancelada) y derivar conversaciones a una persona
- [ ] RAG con la información de cada negocio
- [ ] WhatsApp Cloud API
- [ ] Panel del negocio

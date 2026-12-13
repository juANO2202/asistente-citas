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

## Panel del negocio
`http://localhost:3000/panel`: el personal o el administrador inicia sesión y ve las citas de **su** negocio con
teléfono, y las confirma, cancela o reactiva. Cada cambio queda en la tabla `auditoria`.
- **Cuentas reales:** `python -m app.crear_usuario --email ... --nombre ... --rol admin --negocio <slug>` (la clave
  se pide por teclado, mínimo 10 caracteres).
- **Cuentas de demostración (solo desarrollo):** copia `backend/data/usuarios-demo.ejemplo.json` a
  `backend/data/usuarios-demo.json` (ignorado por git), cambia las claves y pon `ENTORNO=desarrollo` en `backend/.env`.
  Al arrancar, el servidor crea las que falten. Con `ENTORNO=produccion` (el valor por defecto) no se crea ninguna.
- **Conversaciones:** la pestaña "Conversaciones" del panel es la bandeja de las que el asistente derivó. El
  personal las lee, responde (el cliente ve la respuesta en su chat, que consulta cada 4 s) y las marca como
  resueltas; entonces el asistente vuelve a atender si el cliente escribe, con lo que dijo el personal como
  contexto. Leer, responder y resolver quedan en `auditoria` (sin copiar el texto del cliente). Hay un
  límite de 1000 caracteres por respuesta.
- **Resumen y "Mi negocio" (solo administrador):** el resumen muestra las citas por confirmar, las del mes y
  de los próximos 7 días, y cuántas conversaciones resolvió el asistente sin ayuda. "Mi negocio" edita el nombre,
  el saludo, la información general, los servicios con su precio (texto libre: "$30", "desde $15"), el horario
  (hasta 3 tramos por día), la duración de las citas, las preguntas sugeridas y las reglas propias del asistente.
  Lo guardado lo usa el asistente en su siguiente respuesta y se ve en la página pública. El personal no ve
  estas pestañas. Cada cambio queda en `auditoria`, y los de precio con el valor anterior. Si el nuevo horario
  deja fuera citas ya agendadas, el panel avisa cuántas (no se cancelan).
- **Seguridad:** claves con argon2; sesión en una cookie `HttpOnly` (se guarda solo el hash del token, vence a
  las 12 h); 5 claves erróneas bloquean la cuenta 15 minutos; el negocio sale siempre de la cuenta, nunca de la
  URL; los POST de otros orígenes se rechazan. En producción la cookie exige HTTPS, y el frontend y la API deben
  compartir dominio (por ejemplo `app.tudominio.com` y `api.tudominio.com`).

## Base de datos
- Las tablas se manejan con Alembic (`backend/alembic/versions/`). Tras cambiar `app/modelos.py`:
  `alembic revision --autogenerate -m "descripcion"` y revisar el archivo generado.
- Los JSON de `backend/data/` solo siembran la base. Cambios en un JSON existente se aplican con
  `python -m app.sembrar --actualizar`.
- Una cita vigente por negocio, día y hora: lo garantiza un índice único parcial en la base. Cancelar una
  cita libera su hora.
- Las citas que agenda el asistente nacen `por_confirmar`; solo el personal las confirma o cancela. El estado
  lo fija el servidor: el modelo no puede decidirlo.
- Si el cliente pide hablar con una persona, hay una queja o una urgencia, el asistente usa
  `derivar_a_persona`: la conversación queda `derivada` y el asistente deja de responder hasta que una persona
  la resuelva.
- Las conversaciones (`conversaciones` y `mensajes`) se guardan completas, con las llamadas a herramientas, y
  sobreviven a un reinicio del servidor. Los `sesion_id` los genera el servidor: uno desconocido, o de otro
  negocio, abre una conversación nueva.

## Demos por negocio
Cada negocio es un JSON en `backend/data/negocios/` (ejemplos con datos ficticios). `info` es solo el texto libre
(dirección, formas de pago...); los `servicios` y el `horario` van aparte, y el asistente recibe una ficha armada
con los tres. Un JSON antiguo que aún repita servicios y horario dentro de `info` funciona, pero el asistente
los leería dos veces: pásalos a `servicios` y `horario`. Las demos de prospectos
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
- [x] Agente base con 4 herramientas (info, disponibilidad, agendar, derivar a una persona)
- [x] Capa de proveedores de IA intercambiables (`PROVEEDOR_IA=gemini|claude`)
- [x] Landing y chat web con agenda en vivo
- [x] Revisión de la vista móvil (emulada: objetivos táctiles, zoom de iOS, alturas, panel)
- [ ] Probar en un teléfono real: teclado, barra del navegador, muesca y retroceso táctil
- [x] Persistencia en PostgreSQL: negocios y citas, con migraciones
- [x] Persistir los historiales de chat
- [x] Estados de cita (por confirmar, confirmada, cancelada) y derivación de conversaciones a una persona
- [x] Inicio de sesión del negocio y agenda del panel (confirmar, cancelar, reactivar citas)
- [x] Bandeja de conversaciones derivadas: leer, responder como persona y resolver
- [x] Panel del dueño: editar servicios, precios y horarios; resumen de métricas
- [ ] Gestionar usuarios del personal desde el panel (hoy: `python -m app.crear_usuario`)
- [ ] RAG con la información de cada negocio
- [ ] WhatsApp Cloud API
- [ ] Panel del negocio

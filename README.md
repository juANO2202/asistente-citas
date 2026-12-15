# Asistente de citas con IA

Asistente de atención al cliente para negocios pequeños (empezando por consultorios
odontológicos). Responde consultas, muestra disponibilidad y agenda citas por chat web y WhatsApp.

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
- **Equipo (solo administrador):** la pestaña "Equipo" lista a las personas del negocio. El administrador agrega
  personal (nombre, correo y una clave inicial que le dice en persona), da de baja o de alta (la baja cierra sus
  sesiones al instante), y le fija una clave nueva si la olvidó (eso también levanta el bloqueo por intentos
  fallidos). Solo gestiona al **personal** de su negocio: no puede tocar a otros administradores, a sí mismo ni a
  otro negocio, y no puede crear administradores (hasta 25 personas de personal por negocio). Cada persona cambia su
  propia clave con el botón "Mi clave"; eso cierra sus otras sesiones. Todo queda en `auditoria`, nunca con claves.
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

## WhatsApp
Los clientes escriben al número de WhatsApp Business del negocio; el mismo asistente les responde y,
si deriva, el personal contesta desde la bandeja del panel.

1. **En Meta** (developers.facebook.com): crea una app de tipo Business con el producto WhatsApp, agrega el número
   del negocio y crea un token permanente de un usuario del sistema. De ahí salen el *Phone number ID*, el
   *token de acceso* y el *secreto de la app*.
2. **En `backend/.env`:** `WHATSAPP_APP_SECRET`, `WHATSAPP_ACCESS_TOKEN` y un `WHATSAPP_VERIFY_TOKEN` que
   inventas tú (ver `.env.example`). Sin secreto y token de verificación el webhook responde 503.
3. **Vincula el número:** `python -m app.vincular_whatsapp <slug> <phone-number-id>`.
4. **Webhook en Meta:** URL `https://<tu-dominio>/whatsapp/webhook` (debe ser HTTPS y público; para probar desde tu
   PC hace falta un túnel), con el mismo token de verificación, suscrito al campo `messages`.

Cómo funciona:
- **Firma:** cada aviso se acepta solo si su `X-Hub-Signature-256` coincide con el HMAC del cuerpo exacto y el
  secreto de la app. Sin firma válida no se lee nada.
- **Respuesta rápida:** el webhook anota el mensaje y devuelve 200; la IA responde en segundo plano. Meta
  reintenta los avisos, así que cada `wamid` se atiende una sola vez (`whatsapp_recibidos`).
- **Conversaciones:** hay una por contacto. Sigue abierta mientras haya actividad en `WHATSAPP_VENTANA_HORAS` (24 h) o
  mientras espere a una persona; después el cliente empieza una nueva, y así el historial que paga la IA no crece
  sin límite. El asistente ya sabe el número del cliente y no se lo pide.
- **Tope:** cada contacto puede mandar `WHATSAPP_MAX_MENSAJES` (20) cada `WHATSAPP_MAX_MINUTOS` (10); lo que
  sobra se descarta, porque cada mensaje es una llamada a la IA.
- **Personal:** responder una conversación de WhatsApp la envía al cliente. WhatsApp solo permite mensajes libres
  hasta 24 h después del último mensaje del cliente; pasado ese plazo el panel lo dice y no envía. Si el envío
  falla, el mensaje no se guarda y el panel muestra el motivo.
- **Plantilla de reapertura:** pasadas las 24 h, la bandeja cambia la caja de respuesta por el botón "Enviar mensaje
  de reapertura", que manda al cliente la plantilla aprobada por Meta con su nombre y el del negocio. Se puede
  mandar una sola vez por ventana de 24 h (insistir molesta y cuesta), y solo en conversaciones de WhatsApp que
  esperan a una persona. Cuando el cliente responde, vuelve la respuesta libre. Para activarla:
  1. En WhatsApp Manager → *Plantillas de mensajes*, crea una plantilla en español con dos variables en el cuerpo,
     por ejemplo `Hola {{1}}, te escribimos de {{2}} sobre tu consulta. Responde a este mensaje para que podamos
     seguir conversando.` ({{1}} es el nombre del cliente y {{2}} el del negocio). Meta la revisa y decide su
     categoría; si la considera de marketing, cada envío cuesta más.
  2. Cuando esté aprobada, pon su nombre en `WHATSAPP_PLANTILLA_REABRIR` (y el idioma en
     `WHATSAPP_PLANTILLA_IDIOMA`, `es` por defecto) en `backend/.env`. Sin nombre, el botón no se ofrece.
- **Solo texto:** una foto o un audio recibe un aviso de que por ahora solo se leen mensajes de texto.

Sin cuenta de Meta se puede probar todo el recorrido: pon `WHATSAPP_APP_SECRET`, `WHATSAPP_VERIFY_TOKEN` y
`WHATSAPP_ENVIO=consola` en `backend/.env`, reinicia el backend y ejecuta
`python -m app.simular_whatsapp "¿Cuánto cuesta una limpieza?"`. El aviso se firma como el de Meta y la
respuesta sale en el registro del backend. El modo consola solo existe con `ENTORNO=desarrollo`.

## Probar desde el celular
Con la PC y el celular en la misma red Wi-Fi, desde la raíz del proyecto:

```powershell
.\scripts\celular.ps1            # levanta PostgreSQL, backend y frontend escuchando en la red local
.\scripts\celular.ps1 -Detener   # los apaga
```

Muestra la dirección para abrir en el celular (`http://<IP de tu PC>:3000`). La primera vez Windows bloquea las
conexiones entrantes: el script imprime un comando para abrir los puertos 3000 y 8000 (en un PowerShell como
administrador); solo deja pasar conexiones de tu red local. En desarrollo la API acepta páginas abiertas por la IP
de la PC (`ORIGENES_RED_LOCAL`, apagable) y el frontend busca la API en la misma máquina que lo sirvió, así que
no hace falta configurar nada más. En producción solo valen los orígenes de `ORIGENES_PERMITIDOS`. Mientras esté
encendido, cualquiera de tu Wi-Fi puede abrir la app: no lo uses en una red pública. Pendiente de verificar en un
teléfono real: el teclado en pantalla, la barra del navegador, la muesca y el retroceso táctil.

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
- [x] App lista para abrir desde el celular en la red local (`scripts/celular.ps1`)
- [ ] Probar en un teléfono real: teclado, barra del navegador, muesca y retroceso táctil
- [x] Persistencia en PostgreSQL: negocios y citas, con migraciones
- [x] Persistir los historiales de chat
- [x] Estados de cita (por confirmar, confirmada, cancelada) y derivación de conversaciones a una persona
- [x] Inicio de sesión del negocio y agenda del panel (confirmar, cancelar, reactivar citas)
- [x] Bandeja de conversaciones derivadas: leer, responder como persona y resolver
- [x] Panel del dueño: editar servicios, precios y horarios; resumen de métricas
- [x] Gestionar al personal desde el panel (alta, baja, clave nueva) y que cada persona cambie su clave
- [ ] RAG con la información de cada negocio
- [x] WhatsApp Cloud API: webhook firmado, mismo asistente, respuestas del personal desde la bandeja
- [ ] Probar WhatsApp con una cuenta real de Meta (hoy: avisos simulados y el envío contra un servidor falso)
- [x] Plantilla de reapertura para escribir pasadas las 24 horas (falta aprobarla en Meta y probarla con una cuenta real)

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
- **Estados:** una cita es `por_confirmar`, `confirmada` o `cancelada`. Una conversación es `ia`,
  `derivada` o `resuelta`. Derivada: espera a una persona y el asistente calla. Resuelta: una persona la cerró
  y el asistente vuelve a atender si el cliente escribe; si deriva otra vez, se limpia lo de "resuelta".
- **Mensajes del personal:** son turnos con rol `persona` y `autor_id`. Al asistente le llegan como texto
  marcado `[Personal del negocio]` dentro del turno del usuario (las APIs de IA no admiten un tercer rol), y la
  marca se neutraliza si la escribe un cliente. El cliente no ve el nombre de quien respondió.
- **Respuestas al cliente:** el chat consulta `GET /negocios/{slug}/chat/{sesion_id}/novedades` cada 4 s mientras
  la conversación está derivada. El `sesion_id` aleatorio hace de llave; el cliente manda de vuelta el último
  turno recibido, así cada respuesta llega una sola vez. Más adelante, WhatsApp reemplaza esta consulta.
- **Lo que sabe el asistente de un negocio:** `Negocio.ficha()` junta el texto libre (`info`) con los servicios y
  el horario estructurados que edita el administrador. Así lo que el asistente diga no puede contradecir lo que
  hay en el panel. El precio de un servicio es texto libre, porque hay precios como "desde $15".
- **Edición del negocio:** `app/edicion.py` concentra los límites de lo que entra (largos, horario válido y
  sin superposiciones, tramos que caben una cita). Esos textos llegan al prompt del asistente, así que no se
  aceptan campos de más (el slug, el rubro y cómo se presenta el asistente no se editan). Un negocio con datos
  antiguos que no cumplan los límites igual se puede abrir en el panel para corregirlo.
- **Acceso:** el chat público no pide sesión; todo lo de `/panel` sí. Se usa una cookie de sesión opaca y
  revocable (no un JWT): cerrar sesión o desactivar una cuenta surte efecto al instante. Roles y permisos en
  `docs/roles.md`; lo que el panel cambia queda en `auditoria`.
- **WhatsApp:** el webhook (`app/canal_whatsapp.py`) solo verifica la firma, anota el mensaje y responde 200; la
  atención corre en segundo plano porque Meta reintenta lo que tarda. La lógica de atender un mensaje
  (`app/atencion.py`) es la misma que usa el chat web, así que el asistente, las herramientas y la derivación
  no se duplican. El token de acceso vive en el entorno, nunca en la base; la base solo sabe qué número es de
  qué negocio. Los mensajes del mismo contacto se atienden de uno en uno (un candado por contacto): si no, dos
  mensajes seguidos leerían el mismo historial. Si aun así hay un conflicto de escritura no se reintenta: la IA
  ya pudo agendar algo y repetirla duplicaría la cita.
- **Reabrir con plantilla:** WhatsApp solo deja mensajes libres hasta 24 h después del último del cliente. Pasado
  ese plazo la bandeja no ofrece la caja de texto sino un botón que manda la plantilla aprobada, una sola vez por
  ventana. El envío ocurre antes de dejar constancia en la conversación, igual que las respuestas: si Meta la
  rechaza no queda anotado algo que el cliente nunca recibió. El texto de la plantilla vive en Meta; aquí solo se
  guarda su nombre y las dos variables (cliente y negocio), limpiadas porque Meta rechaza saltos de línea.
- **Equipo:** el administrador gestiona al personal de su negocio con operaciones que nunca alcanzan a
  administradores, a otros negocios ni a sí mismo (se filtra por rol y negocio dentro de `Cuentas`, no solo en la
  ruta). Dar de baja o cambiar una clave borra las sesiones de esa persona en el mismo instante.
- **Red local en desarrollo:** `origen_permitido()` acepta, solo con `ENTORNO=desarrollo`, páginas abiertas por una
  IP privada con el puerto del frontend; sirve para probar desde el celular y no existe en producción.
- **Privacidad:** se guarda lo mínimo (nombre, teléfono, motivo). Sin datos clínicos. En WhatsApp además se guarda
  el número del cliente y el nombre de su perfil; los mensajes pasan por el proveedor de IA, así que en
  producción hace falta un plan de pago (ver arriba).
- **Interfaz en móvil:** las reglas de plataforma viven en `frontend/src/app/globals.css` y se activan por
  capacidad, no por ancho de pantalla ni por user agent. Con `(pointer: coarse)`: campos de 16 px (si no, iOS
  hace zoom al enfocarlos) y objetivos táctiles de 44 px; los enlaces que lo necesitan llevan la clase `tap`.
  Los `:hover` van solo con `(hover: hover)` (Tailwind ya lo hace), así que no quedan pegados tras tocar. Las
  alturas de pantalla usan `dvh`, no `vh`, para que la barra del navegador no las desborde. `viewport-fit=cover`
  deja la página llegar a los bordes y los pies fijos se apartan con `env(safe-area-inset-*)`. Las listas con
  scroll propio llevan `overscroll-contain` para no arrastrar la página.

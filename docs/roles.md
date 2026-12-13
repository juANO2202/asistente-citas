# Roles y permisos

## Roles

| Rol | Quién es | Cómo entra |
|---|---|---|
| **Cliente final** | Paciente o cliente del negocio | Sin cuenta: chat web o WhatsApp |
| **Personal** | Recepcionista o asistente del negocio | Cuenta con usuario y contraseña |
| **Administrador del negocio** | Dueño o encargado | Cuenta con usuario y contraseña |
| **Superadministrador** | Quien opera la plataforma | Cuenta propia, con acceso auditado |
| **Agente de IA** | Rol técnico, no es una persona | Lo ejecuta el sistema por sesión |

## Qué puede hacer cada uno

| Acción | Cliente | Personal | Admin negocio | Superadmin | Agente IA |
|---|:-:|:-:|:-:|:-:|:-:|
| Consultar información pública del negocio | sí | sí | sí | sí | sí |
| Ver disponibilidad | sí | sí | sí | sí | sí |
| Agendar su propia cita | sí | sí | sí | — | sí |
| Ver la agenda completa | — | sí | sí | solo soporte | solo del chat |
| Confirmar, cancelar o reprogramar citas | — | sí | sí | — | — |
| Atender conversaciones derivadas a una persona | — | sí | sí | — | — |
| Editar servicios, precios y horarios | — | — | sí | sí | — |
| Gestionar usuarios del personal | — | — | sí | sí | — |
| Ver métricas del negocio | — | — | sí | sí | — |
| Conectar WhatsApp del negocio | — | — | sí | sí | — |
| Crear y desactivar negocios | — | — | — | sí | — |
| Planes, facturación y costo de IA | — | — | — | sí | — |
| Leer conversaciones de un negocio | — | sí | sí | con motivo registrado | — |

## Reglas que no se negocian
1. **Aislamiento por negocio.** Todo dato lleva el identificador del negocio y toda consulta lo filtra. Un negocio nunca ve datos de otro.
2. **El agente de IA tiene permisos mínimos.** Solo puede usar sus cuatro herramientas (info, disponibilidad, agendar y derivar a una persona), y siempre sobre el negocio de la sesión. Las citas que agenda quedan por confirmar: nunca las confirma ni las cancela. No lee otras agendas ni modifica información del negocio.
3. **Datos mínimos.** Se guarda nombre, teléfono y motivo. Sin datos clínicos.
4. **Auditoría.** Se registra quién cambió precios, canceló una cita o leyó una conversación. El superadministrador no entra a las conversaciones sin dejar un motivo.
5. **El cliente final no tiene cuenta.** Si más adelante puede cancelar su cita, se verifica con su teléfono, nunca con un enlace público adivinable.

## Orden de construcción
1. **Ahora:** Cliente final y Agente de IA (ya existen en las demos).
2. **Siguiente:** Administrador del negocio, con panel para editar información y ver la agenda. El Superadministrador opera por scripts mientras haya pocos clientes.
3. **Después:** Personal (recepción), con confirmar y cancelar citas y bandeja de conversaciones derivadas (ya construido, junto al login).
   El administrador ya edita servicios, precios y horarios y ve métricas; falta gestionar a su personal desde el panel.
4. **Al final:** panel de Superadministrador con planes, facturación y costos de IA.

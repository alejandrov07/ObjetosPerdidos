# API REST — Sistema de Objetos Perdidos

Todas las rutas (excepto `/api/register` y `/api/login`) requieren el header:

```
Authorization: Bearer <access_token>
```

El token se obtiene en `/api/login` y expira según `expires_in` (segundos).

Formato de respuesta uniforme: todo endpoint devuelve JSON con al menos
`success: true|false`. En error, además incluye `message`.

---

## Auth — `/api/*`

### POST /api/register
Registra un usuario nuevo. Solo acepta correo institucional (`@est.unibe.edu.do`).

**Body**
```json
{ "email": "nombre@est.unibe.edu.do", "password": "mínimo6caracteres" }
```

**200 OK** (confirmación de correo desactivada)
```json
{ "success": true, "access_token": "...", "requiere_confirmacion": false }
```

**200 OK** (confirmación de correo activada)
```json
{ "success": true, "requiere_confirmacion": true, "message": "..." }
```

**400** — correo fuera de dominio, contraseña corta, o registro falló.

---

### POST /api/login
**Body**
```json
{ "email": "nombre@est.unibe.edu.do", "password": "..." }
```

**200 OK**
```json
{ "success": true, "access_token": "...", "expires_in": 3600 }
```

**401** — correo o contraseña incorrectos.

---

### GET /api/me
🔒 Requiere token.

Devuelve el perfil (`profiles`) del usuario autenticado, incluyendo `rol`
(`usuario` | `moderador`).

**200 OK**
```json
{ "success": true, "profile": { "user_id": "...", "email": "...", "rol": "usuario", ... } }
```

---

## Objetos — `/api/objetos`

Todas 🔒 requieren token. RLS de Supabase decide qué filas puede ver/editar
cada usuario; un 403 aquí normalmente significa "RLS te bloqueó", no un bug.

### GET /api/objetos
Lista objetos. Query params opcionales para filtrar: `tipo`
(`perdido`|`encontrado`), `categoria`, `estado`.

```
GET /api/objetos?tipo=perdido&estado=activo
```

**200 OK**
```json
{ "success": true, "objetos": [ { "id": "...", "tipo": "perdido", ... } ] }
```

### POST /api/objetos
**Body** (`tipo`, `categoria`, `descripcion`, `fecha_evento` requeridos)
```json
{
  "tipo": "perdido",
  "categoria": "electrónica",
  "descripcion": "Audífonos negros marca Sony",
  "ubicacion": "Biblioteca, 2do piso",
  "fecha_evento": "2026-08-01"
}
```
`reportado_por` se asigna automáticamente al usuario del token (nunca se
confía en un valor enviado por el cliente).

**201 Created** → `{ "success": true, "objeto": {...} }`
**400** — faltan campos o `tipo` inválido.

### GET /api/objetos/{id}
**200 OK** → `{ "success": true, "objeto": {...} }`
**404** — no existe o RLS lo oculta.

### PUT /api/objetos/{id}
Solo campos editables: `categoria`, `descripcion`, `ubicacion`,
`fecha_evento`, `estado`.

**Body** (parcial, solo lo que cambia)
```json
{ "estado": "resuelto" }
```
**200 OK** → `{ "success": true, "objeto": {...} }`
**400** — no se envió ningún campo válido.
**403** — sin permiso o no existe (RLS no distingue las dos cosas).

### DELETE /api/objetos/{id}
**200 OK** → `{ "success": true }`
**403** — sin permiso o no existe.

---

## Reclamos — `/api/reclamos`

Todas 🔒 requieren token. Las operaciones de cambio de estado usan RPCs
atómicos de Postgres (`crear_reclamo`, `resolver_reclamo`,
`cancelar_reclamo`) para que el reclamo y su fila de auditoría se escriban
en una sola transacción.

### GET /api/reclamos
**200 OK** → `{ "success": true, "reclamos": [...] }`

### POST /api/reclamos
**Body**
```json
{ "objeto_id": "uuid-del-objeto" }
```
**201 Created** → `{ "success": true, "reclamo": {...} }`
**400** — falta `objeto_id` o el objeto ya no está activo.

### POST /api/reclamos/{id}/resolver
Solo moderadores (lo valida el RPC vía RLS/policy en Postgres).

**Body**
```json
{ "estado": "aprobado", "nota": "Se verificó identidad con carnet." }
```
`estado` debe ser `"aprobado"` o `"rechazado"`.

**200 OK** → `{ "success": true, "reclamo": {...} }`
**403** — quien llama no es moderador.

### POST /api/reclamos/{id}/cancelar
Solo el dueño del reclamo, y solo si sigue `pendiente`.

**200 OK** → `{ "success": true, "reclamo": {...} }`
**403** — no es tuyo o ya no está pendiente.

### GET /api/reclamos/{id}/auditoria
Historial de cambios de estado de un reclamo, ordenado cronológicamente.

**200 OK** → `{ "success": true, "auditoria": [ {...}, {...} ] }`

---

## Admin — `/api/admin`

### POST /api/admin/promover
🔒 Requiere token. Cambia el rol (`usuario` ↔ `moderador`) de un perfil.
Tiene dos caminos de autorización, mutuamente excluyentes:

1. **Un moderador ya existente** promueve a un tercero por correo.
   **Body:**
```json
   { "rol": "moderador", "email": "otro@est.unibe.edu.do" }
```
2. **Bootstrap** (mientras no exista ningún moderador): el llamante se
   auto-promueve enviando el secreto de servidor en un header.
   **Headers:** `X-Bootstrap-Secret: <ADMIN_BOOTSTRAP_SECRET>`
   **Body:** `{ "rol": "moderador" }` (el correo objetivo es el propio del token)

**200 OK** → `{ "success": true, "profile": {...} }`
**400** — `rol` inválido, o falta `email` cuando lo exige el camino 1.
**403** — no es moderador y el secreto de bootstrap no coincide.
**404** — no se encontró un perfil con ese correo.
**500** — `SUPABASE_SERVICE_ROLE_KEY` no configurada en el servidor.

---

## Códigos de error comunes

| Código | Significado en este API |
|--------|--------------------------|
| 400 | Body inválido / faltan campos |
| 401 | Token ausente, inválido o expirado |
| 403 | RLS o política de negocio bloqueó la operación |
| 404 | Recurso no existe (o RLS lo oculta, indistinguible a propósito) |
| 500 | Error de configuración del servidor (p. ej. falta service role key) |
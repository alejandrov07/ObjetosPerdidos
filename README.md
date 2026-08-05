# Backend — Sistema de Objetos Perdidos y Encontrados

Reescritura del backend con autenticación JWT stateless (Supabase como
proveedor de identidad) y CRUD real de `objetos` y `reclamos`.

## Estructura de carpetas

```
flask_backend/
├── app.py                    → application factory, registra los blueprints
├── requirements.txt
├── .env.example
├── .gitignore
├── routers/                  → equivalente a los "routers" que menciona el profesor
│   ├── auth_router.py        → /api/register, /api/login, /api/me
│   ├── objetos_router.py     → CRUD de objetos
│   └── reclamos_router.py    → crear / resolver / cancelar reclamos + auditoría
├── auth/                     → utilidades de autenticación (no rutas)
│   └── decorators.py         → decorador @jwt_required
└── services/                 → capa de acceso a datos (equivalente a "database/")
    └── supabase_client.py    → cliente anon (Auth) y cliente por-usuario (RLS)
```

Esta organización es una traducción directa de la estructura que el
profesor puso como ejemplo (`routers/, models/, schemas/, services/, auth/,
database/`). No hay `models/` ni `schemas/` porque Supabase no usa un ORM
propio de Flask — el "modelo de datos" vive en `supabase_schema.sql`, no en
clases de Python.

## Qué cambió respecto a la versión anterior (la de sesión de Flask)

- **Ya no hay `FLASK_SECRET_KEY` ni cookie de sesión.** El JWT que emite
  Supabase en `/api/login` viaja directo a React, que lo guarda en memoria y
  lo manda en cada petición como `Authorization: Bearer <token>`.
- **`@jwt_required` reemplaza a `@login_required`.** Valida el token en cada
  petición llamando a `supabase.auth.get_user(token)` — no hay nada que
  "recordar" entre peticiones.
- **`client_as_user(token)` es la pieza clave de seguridad.** Cada petición
  crea un cliente de Supabase que actúa con la identidad real del usuario
  (su JWT), para que las políticas de RLS de `supabase_schema.sql` se
  apliquen de verdad. Si en algún punto usas el cliente `supabase_anon` para
  leer/escribir datos de negocio (no solo Auth), estarías saltándote RLS por
  accidente — revísalo si algo se comporta raro.

## Puesta en marcha

```bash
python -m venv venv
venv\Scripts\Activate.ps1        # Windows PowerShell (o el que corresponda)
python -m pip install -r requirements.txt
cp .env.example .env             # y rellena tus credenciales reales
python app.py
```

El servidor corre en `http://127.0.0.1:5000`. Antes de probar nada, corre
`supabase_schema.sql` y luego `supabase_functions.sql` en el SQL Editor de
tu proyecto de Supabase (en ese orden).

## Probar sin frontend todavía (con curl)

```bash
# Registro (correo institucional obligatorio)
curl -X POST http://127.0.0.1:5000/api/register \
  -H "Content-Type: application/json" \
  -d '{"email":"tunombre@est.unibe.edu.do","password":"contrasena123"}'

# Login → guarda el access_token de la respuesta
curl -X POST http://127.0.0.1:5000/api/login \
  -H "Content-Type: application/json" \
  -d '{"email":"tunombre@est.unibe.edu.do","password":"contrasena123"}'

# Usar el token en una ruta protegida
curl http://127.0.0.1:5000/api/me \
  -H "Authorization: Bearer PEGA_AQUI_EL_ACCESS_TOKEN"
```

## Nota sobre confirmación de correo

Si `Authentication → Providers → Email → Confirm email` está activado en tu
proyecto de Supabase, `/api/register` no devuelve sesión inmediata — el
usuario debe confirmar por correo antes de poder hacer login. Para pruebas
de clase, desactivar esa opción simplifica las demos, pero es una decisión
tuya según qué tan realista quieras que se vea el flujo.

## Qué falta (para que quede completo con el rubric)

- El frontend en React que consuma esta API (guardar el token en contexto,
  `PrivateRoute`, formularios de login/registro/CRUD).
- Manejo de expiración del token en el frontend (el `expires_in` que
  devuelve `/api/login` es justo para eso).
- Un endpoint de administración para promover a alguien a `moderador` (hoy
  no existe ninguno — todo usuario nuevo queda como `usuario` en `profiles`,
  a propósito, para no dejar una puerta de escalación de privilegios sin
  proteger).

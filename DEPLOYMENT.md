# Notas de despliegue — Fase 4

Arquitectura: backend Flask (API) + frontend React (SPA) + Supabase (ya
hosteado, no requiere despliegue propio). Backend y frontend se despliegan
por separado.

## Backend (Flask)

Opciones gratuitas/razonables para un proyecto de clase: **Render** o
**Railway**. Ambos detectan `requirements.txt` automáticamente.

Pasos generales (Render como ejemplo):
1. Conectar el repo de GitHub.
2. Root directory: la carpeta donde está `app.py`.
3. Build command: `pip install -r requirements.txt`
4. Start command: `gunicorn app:app` (agregar `gunicorn` a
   `requirements.txt` — Flask's dev server con `debug=True` no se usa en
   producción).
5. Variables de entorno a configurar en el panel del servicio (las mismas
   claves del `.env`, nunca subir el `.env` mismo):
   - `SUPABASE_URL`
   - `SUPABASE_ANON_KEY`
   - `SUPABASE_SERVICE_ROLE_KEY`
   - `FRONTEND_ORIGIN` → la URL pública del frontend ya desplegado (para CORS)
   - `ADMIN_BOOTSTRAP_SECRET`

## Frontend (React/Vite)

**Vercel** o **Netlify**, ambos con build automático de Vite.

1. Conectar el repo, root directory: `frontend/`.
2. Build command: `npm run build`
3. Output directory: `dist`
4. Variable de entorno (revisar `frontend/.env.example` para el nombre
   exacto usado en `frontend/src/services/api.js`):
   - `VITE_API_URL` → la URL pública del backend ya desplegado en Render/Railway

## Orden recomendado

1. Desplegar backend primero (necesitas su URL pública para configurar el frontend).
2. Desplegar frontend con `VITE_API_URL` apuntando al backend.
3. Volver al backend y actualizar `FRONTEND_ORIGIN` con la URL real del
   frontend ya desplegado (si pusiste `localhost` antes, CORS bloqueará todo).
4. Probar el flujo completo: registro → login → crear objeto → reclamo →
   promover moderador (bootstrap) → resolver reclamo.

## Antes de desplegar

- Quitar `debug=True` de `app.run()` en `app.py` (o dejarlo condicionado a
  una variable de entorno tipo `FLASK_DEBUG`).
- Confirmar que `.env` y `frontend/.env` están en `.gitignore` (ya lo están,
  pero revisa que nunca se hayan subido a un commit anterior).
- Correr `supabase_schema.sql` y `supabase_functions.sql` en el proyecto de
  Supabase de producción, si usas uno distinto al de desarrollo.
# Frontend — Sistema de Objetos Perdidos y Encontrados

React (Vite) + Tailwind v4 + React Router. Consume la API de `flask_backend/`.

## Puesta en marcha

```powershell
npm install
copy .env.example .env
# Edita .env solo si tu backend Flask NO corre en http://127.0.0.1:5000

npm run dev
```

Abre la URL que te muestre la terminal (por defecto `http://localhost:5173`).

**Requisito:** el backend Flask debe estar corriendo en paralelo (`python app.py`
en la carpeta `flask_backend/`), en otra ventana de terminal. Este frontend
no funciona solo — todas las páginas dependen de la API.

## Estructura

```
src/
├── context/AuthContext.jsx   → guarda el JWT en memoria (nunca localStorage)
├── services/
│   ├── api.js                → fetch wrapper, adjunta el header Authorization
│   ├── objetos.js            → llamadas CRUD de objetos
│   └── reclamos.js           → crear/resolver/cancelar reclamos + auditoría
├── components/
│   ├── PrivateRoute.jsx       → protege rutas que requieren sesión
│   └── Layout.jsx             → navbar + estructura común
└── pages/
    ├── LoginPage.jsx / RegisterPage.jsx
    ├── ObjetosListPage.jsx     → listado con filtros
    ├── ObjetoFormPage.jsx      → crear Y editar (misma página)
    └── ObjetoDetailPage.jsx    → detalle + reclamar + aprobar/rechazar + auditoría
```

## Por qué el token vive solo en memoria

La asignación pide explícitamente "almacenamiento en memoria/contexto, nunca
hardcodeado". Esto tiene una consecuencia real que no es un bug: **si recargas
la página estando logueado, se cierra la sesión**. Es el costo aceptado a
cambio de que un ataque XSS no pueda robar el token leyendo `localStorage`.

## Para probar el flujo de moderador

Ahora mismo no existe ningún endpoint para promover a alguien a moderador (a
propósito, para no dejar una escalación de privilegios sin proteger). Para
probar el botón de "Aprobar/Rechazar" en `ObjetoDetailPage`, promuévete
manualmente en Supabase:

`Table Editor → profiles → tu fila → cambia "rol" a "moderador"`

Después, vuelve a iniciar sesión en la app (el perfil se recarga en el login).

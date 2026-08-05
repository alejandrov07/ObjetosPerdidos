# services/supabase_client.py
#
# Capa de acceso a datos: todo lo que habla con Supabase pasa por aquí.

import os
from supabase import create_client, Client

SUPABASE_URL = os.environ["SUPABASE_URL"]
SUPABASE_ANON_KEY = os.environ["SUPABASE_ANON_KEY"]
SUPABASE_SERVICE_ROLE_KEY = os.environ.get("SUPABASE_SERVICE_ROLE_KEY")

# Cliente sin identidad de usuario: solo para operaciones de Supabase Auth
# (registro, login), que no dependen de Row Level Security.
supabase_anon: Client = create_client(SUPABASE_URL, SUPABASE_ANON_KEY)

# Cliente con la service_role key: IGNORA por completo todas las políticas
# de RLS. Se usa exclusivamente en routers/admin_router.py. Es opcional
# (None si no está configurada) para que el resto de la app funcione sin
# ella durante el desarrollo normal.
supabase_admin: Client | None = (
    create_client(SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY)
    if SUPABASE_SERVICE_ROLE_KEY
    else None
)


def client_as_user(token: str) -> Client:
    """Crea un cliente de Supabase que actúa CON la identidad del usuario
    (su JWT), para que las políticas de RLS se evalúen según auth.uid()
    del usuario real. Se crea uno NUEVO por cada petición HTTP."""
    client = create_client(SUPABASE_URL, SUPABASE_ANON_KEY)
    client.postgrest.auth(token)
    return client
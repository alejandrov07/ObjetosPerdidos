# auth/decorators.py
#
# Reemplaza por completo la sesión de servidor de la versión anterior. Cada
# petición trae su propio JWT en el header Authorization; no hay estado
# guardado en el servidor entre peticiones (auth stateless, como pide la
# asignación).

from functools import wraps
from flask import request, jsonify, g
from services.supabase_client import supabase_anon


def jwt_required(f):
    """Exige un header 'Authorization: Bearer <token>' válido. Si el token
    es válido, deja al usuario disponible en g.user y el token crudo en
    g.token (para que la ruta pueda armar un cliente de Supabase con la
    identidad correcta vía client_as_user)."""

    @wraps(f)
    def wrapper(*args, **kwargs):
        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            return jsonify(success=False, message="Falta el token de autenticación."), 401

        token = auth_header.split(" ", 1)[1].strip()

        try:
            user_response = supabase_anon.auth.get_user(token)
        except Exception:
            return jsonify(success=False, message="Token inválido o expirado."), 401

        if not user_response or not user_response.user:
            return jsonify(success=False, message="Token inválido o expirado."), 401

        g.user = user_response.user
        g.token = token
        return f(*args, **kwargs)

    return wrapper

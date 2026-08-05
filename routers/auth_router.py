# routers/auth_router.py
#
# Registro, login y "quién soy". A diferencia de la versión anterior, login
# ya NO guarda una sesión en Flask: devuelve el JWT de Supabase directo al
# frontend, que es quien lo guarda (en memoria/contexto de React) y lo manda
# de vuelta en cada petición protegida.

from flask import Blueprint, request, jsonify, g
from auth.decorators import jwt_required
from services.supabase_client import supabase_anon, client_as_user

auth_bp = Blueprint("auth", __name__, url_prefix="/api")

DOMINIO_PERMITIDO = "@est.unibe.edu.do"


@auth_bp.route("/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""

    # Validación de dominio institucional. Esta es la primera línea de
    # defensa; la segunda vive en la base de datos (ver supabase_schema.sql,
    # el CHECK de profiles.email) por si alguien se salta este backend.
    if not email.endswith(DOMINIO_PERMITIDO):
        return jsonify(
            success=False,
            message=f"Debes registrarte con un correo institucional ({DOMINIO_PERMITIDO}).",
        ), 400

    if len(password) < 6:
        return jsonify(success=False, message="La contraseña debe tener al menos 6 caracteres."), 400

    try:
        result = supabase_anon.auth.sign_up({"email": email, "password": password})
    except Exception as exc:
        # No exponemos el error interno de Supabase (podría revelar si un
        # correo ya está registrado); mensaje genérico.
        return jsonify(success=False, message="No se pudo completar el registro. Verifica tus datos."), 400

    if result.session:
        # El proyecto tiene la confirmación de correo desactivada: ya hay
        # sesión utilizable de inmediato.
        return jsonify(success=True, access_token=result.session.access_token, requiere_confirmacion=False)

    return jsonify(
        success=True,
        requiere_confirmacion=True,
        message="Registro exitoso. Revisa tu correo institucional para confirmar la cuenta antes de iniciar sesión.",
    )


@auth_bp.route("/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""

    try:
        result = supabase_anon.auth.sign_in_with_password({"email": email, "password": password})
    except Exception:
        # Mensaje genérico a propósito: no reveles si falló el correo o la
        # contraseña específicamente (evita enumeración de cuentas).
        return jsonify(success=False, message="Correo o contraseña incorrectos."), 401

    return jsonify(
        success=True,
        access_token=result.session.access_token,
        expires_in=result.session.expires_in,
    )


@auth_bp.route("/me", methods=["GET"])
@jwt_required
def me():
    db = client_as_user(g.token)
    result = db.table("profiles").select("*").eq("user_id", g.user.id).single().execute()
    return jsonify(success=True, profile=result.data)

# routers/admin_router.py
#
# Único propósito: cambiar el rol de un perfil (usuario ↔ moderador). Es una
# escalación de privilegios por definición, así que tiene DOS caminos de
# entrada distintos y ningún tercero:
#
#   1. Un moderador YA existente promueve/degrada a otra persona por correo.
#   2. Camino de arranque (bootstrap): mientras no exista ningún moderador,
#      una llave secreta de servidor (ADMIN_BOOTSTRAP_SECRET) permite
#      promoverse a SÍ MISMO, nunca a un tercero. Esto evita depender para
#      siempre de editar la tabla a mano desde el dashboard de Supabase.
#
# La escritura real usa supabase_admin (service_role, ignora RLS) porque
# ningún cliente con JWT de usuario normal puede actualizar profiles.rol —
# eso está bloqueado a propósito en supabase_schema.sql.

import os
from flask import Blueprint, request, jsonify, g
from auth.decorators import jwt_required
from services.supabase_client import client_as_user, supabase_admin

admin_bp = Blueprint("admin", __name__, url_prefix="/api/admin")

ADMIN_BOOTSTRAP_SECRET = os.environ.get("ADMIN_BOOTSTRAP_SECRET")


@admin_bp.route("/promover", methods=["POST"])
@jwt_required
def promover():
    if supabase_admin is None:
        return jsonify(
            success=False,
            message="SUPABASE_SERVICE_ROLE_KEY no está configurada en el servidor.",
        ), 500

    data = request.get_json(silent=True) or {}
    nuevo_rol = data.get("rol")
    if nuevo_rol not in ("usuario", "moderador"):
        return jsonify(success=False, message='rol debe ser "usuario" o "moderador".'), 400

    db_as_caller = client_as_user(g.token)
    caller_profile = (
        db_as_caller.table("profiles").select("rol").eq("user_id", g.user.id).single().execute()
    )
    caller_es_moderador = bool(caller_profile.data) and caller_profile.data["rol"] == "moderador"

    bootstrap_secret = request.headers.get("X-Bootstrap-Secret")
    bootstrap_valido = bool(ADMIN_BOOTSTRAP_SECRET) and bootstrap_secret == ADMIN_BOOTSTRAP_SECRET

    if caller_es_moderador:
        email_objetivo = data.get("email")
        if not email_objetivo:
            return jsonify(success=False, message="Falta el correo del usuario a modificar."), 400
    elif bootstrap_valido:
        email_objetivo = g.user.email
    else:
        return jsonify(success=False, message="No autorizado para cambiar roles."), 403

    result = (
        supabase_admin.table("profiles").update({"rol": nuevo_rol}).eq("email", email_objetivo).execute()
    )
    if not result.data:
        return jsonify(success=False, message="No se encontró un perfil con ese correo."), 404

    return jsonify(success=True, profile=result.data[0])
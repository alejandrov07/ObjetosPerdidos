# routers/reclamos_router.py
#
# Crear, resolver y cancelar reclamos. Cada operación que cambia el estado
# de un reclamo llama a una función RPC de Postgres (ver
# supabase_functions.sql) en vez de hacer dos .insert()/.update() sueltos —
# así el reclamo y su fila de auditoría se crean en una sola transacción
# atómica: o se guardan los dos, o no se guarda ninguno.

from flask import Blueprint, request, jsonify, g
from auth.decorators import jwt_required
from services.supabase_client import client_as_user

reclamos_bp = Blueprint("reclamos", __name__, url_prefix="/api/reclamos")


@reclamos_bp.route("", methods=["GET"])
@jwt_required
def listar_reclamos():
    db = client_as_user(g.token)
    query = db.table("reclamos").select("*")

    objeto_id = request.args.get("objeto_id")
    if objeto_id:
        query = query.eq("objeto_id", objeto_id)

    result = query.order("created_at", desc=True).execute()
    return jsonify(success=True, reclamos=result.data)


@reclamos_bp.route("", methods=["POST"])
@jwt_required
def crear_reclamo():
    data = request.get_json(silent=True) or {}
    objeto_id = data.get("objeto_id")
    if not objeto_id:
        return jsonify(success=False, message="Falta objeto_id."), 400

    db = client_as_user(g.token)
    try:
        result = db.rpc("crear_reclamo", {"p_objeto_id": objeto_id}).execute()
    except Exception:
        return jsonify(success=False, message="No se pudo crear el reclamo (¿el objeto ya no está activo?)."), 400

    return jsonify(success=True, reclamo=result.data), 201


@reclamos_bp.route("/<reclamo_id>/resolver", methods=["POST"])
@jwt_required
def resolver_reclamo(reclamo_id):
    data = request.get_json(silent=True) or {}
    nueva_estado = data.get("estado")
    nota = data.get("nota")

    if nueva_estado not in ("aprobado", "rechazado"):
        return jsonify(success=False, message='estado debe ser "aprobado" o "rechazado".'), 400

    db = client_as_user(g.token)
    try:
        result = db.rpc(
            "resolver_reclamo",
            {"p_reclamo_id": reclamo_id, "p_nueva_estado": nueva_estado, "p_nota": nota},
        ).execute()
    except Exception:
        return jsonify(success=False, message="No se pudo resolver el reclamo (¿eres moderador?)."), 403

    return jsonify(success=True, reclamo=result.data)


@reclamos_bp.route("/<reclamo_id>/cancelar", methods=["POST"])
@jwt_required
def cancelar_reclamo(reclamo_id):
    db = client_as_user(g.token)
    try:
        result = db.rpc("cancelar_reclamo", {"p_reclamo_id": reclamo_id}).execute()
    except Exception:
        return jsonify(success=False, message="No se pudo cancelar (¿sigue pendiente y es tuyo?)."), 403

    return jsonify(success=True, reclamo=result.data)


@reclamos_bp.route("/<reclamo_id>/auditoria", methods=["GET"])
@jwt_required
def auditoria_reclamo(reclamo_id):
    db = client_as_user(g.token)
    result = (
        db.table("auditoria_reclamos")
        .select("*")
        .eq("reclamo_id", reclamo_id)
        .order("created_at")
        .execute()
    )
    return jsonify(success=True, auditoria=result.data)

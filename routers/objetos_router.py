# routers/objetos_router.py
#
# CRUD de la entidad "objetos" (perdidos/encontrados). RLS en Supabase es
# quien realmente decide qué fila puede leer/editar/borrar cada usuario;
# este router solo traduce peticiones HTTP a llamadas de Supabase y traduce
# "RLS bloqueó esto" en una respuesta HTTP entendible.

from flask import Blueprint, request, jsonify, g
from auth.decorators import jwt_required
from services.supabase_client import client_as_user

objetos_bp = Blueprint("objetos", __name__, url_prefix="/api/objetos")

CAMPOS_EDITABLES = {"categoria", "descripcion", "ubicacion", "fecha_evento", "estado"}


@objetos_bp.route("", methods=["GET"])
@jwt_required
def listar_objetos():
    db = client_as_user(g.token)
    query = db.table("objetos").select("*")

    for campo in ("tipo", "categoria", "estado"):
        valor = request.args.get(campo)
        if valor:
            query = query.eq(campo, valor)

    result = query.order("created_at", desc=True).execute()
    return jsonify(success=True, objetos=result.data)


@objetos_bp.route("", methods=["POST"])
@jwt_required
def crear_objeto():
    data = request.get_json(silent=True) or {}
    requeridos = ["tipo", "categoria", "descripcion", "fecha_evento"]
    faltantes = [campo for campo in requeridos if not data.get(campo)]
    if faltantes:
        return jsonify(success=False, message=f"Faltan campos: {', '.join(faltantes)}"), 400

    if data["tipo"] not in ("perdido", "encontrado"):
        return jsonify(success=False, message='tipo debe ser "perdido" o "encontrado".'), 400

    nuevo = {
        "tipo": data["tipo"],
        "categoria": data["categoria"],
        "descripcion": data["descripcion"],
        "ubicacion": data.get("ubicacion"),
        "fecha_evento": data["fecha_evento"],
        # Nunca confiar en un reportado_por que venga del cliente: siempre
        # el usuario autenticado de la petición.
        "reportado_por": g.user.id,
    }

    db = client_as_user(g.token)
    result = db.table("objetos").insert(nuevo).execute()
    return jsonify(success=True, objeto=result.data[0]), 201


@objetos_bp.route("/<objeto_id>", methods=["GET"])
@jwt_required
def obtener_objeto(objeto_id):
    db = client_as_user(g.token)
    result = db.table("objetos").select("*").eq("id", objeto_id).single().execute()
    if not result.data:
        return jsonify(success=False, message="Objeto no encontrado."), 404
    return jsonify(success=True, objeto=result.data)


@objetos_bp.route("/<objeto_id>", methods=["PUT"])
@jwt_required
def actualizar_objeto(objeto_id):
    data = request.get_json(silent=True) or {}
    cambios = {k: v for k, v in data.items() if k in CAMPOS_EDITABLES}
    if not cambios:
        return jsonify(success=False, message="No enviaste campos válidos para actualizar."), 400

    db = client_as_user(g.token)
    result = db.table("objetos").update(cambios).eq("id", objeto_id).execute()

    if not result.data:
        # Con RLS, un update sin permiso simplemente no afecta filas — no
        # lanza una excepción. Por eso el "sin datos" se traduce a 403 y no
        # a un error 500.
        return jsonify(success=False, message="No se pudo actualizar: no tienes permiso o el objeto no existe."), 403

    return jsonify(success=True, objeto=result.data[0])


@objetos_bp.route("/<objeto_id>", methods=["DELETE"])
@jwt_required
def eliminar_objeto(objeto_id):
    db = client_as_user(g.token)
    result = db.table("objetos").delete().eq("id", objeto_id).execute()

    if not result.data:
        return jsonify(success=False, message="No se pudo eliminar: no tienes permiso o el objeto no existe."), 403

    return jsonify(success=True)

// src/pages/ObjetoDetailPage.jsx

import { useEffect, useState, useCallback } from "react";
import { useParams, useNavigate, Link } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { obtenerObjeto, eliminarObjeto } from "../services/objetos";
import {
  listarReclamos,
  crearReclamo,
  resolverReclamo,
  cancelarReclamo,
  auditoriaReclamo,
} from "../services/reclamos";

const ESTADO_RECLAMO_STYLES = {
  pendiente: "bg-amber-50 text-amber-700 border-amber-200",
  aprobado: "bg-emerald-50 text-emerald-700 border-emerald-200",
  rechazado: "bg-rose-50 text-rose-700 border-rose-200",
  cancelado: "bg-slate-100 text-slate-500 border-slate-200",
};

export default function ObjetoDetailPage() {
  const { id } = useParams();
  const { token, profile } = useAuth();
  const navigate = useNavigate();

  const [objeto, setObjeto] = useState(null);
  const [reclamos, setReclamos] = useState([]);
  const [auditoriaPorReclamo, setAuditoriaPorReclamo] = useState({});
  const [error, setError] = useState("");
  const [mensaje, setMensaje] = useState("");
  const [cargando, setCargando] = useState(true);

  const esModerador = profile?.rol === "moderador";
  const esDueno = objeto && profile && objeto.reportado_por === profile.user_id;
  const miReclamoPendiente = reclamos.find(
    (r) => r.reclamado_por === profile?.user_id && r.estado === "pendiente"
  );

  const cargar = useCallback(async () => {
    setCargando(true);
    const [objData, reclamosData] = await Promise.all([
      obtenerObjeto(token, id),
      listarReclamos(token, id),
    ]);
    if (objData.success) setObjeto(objData.objeto);
    else setError(objData.message);

    if (reclamosData.success) setReclamos(reclamosData.reclamos);
    setCargando(false);
  }, [token, id]);

  useEffect(() => {
    cargar();
  }, [cargar]);

  async function verAuditoria(reclamoId) {
    const data = await auditoriaReclamo(token, reclamoId);
    if (data.success) {
      setAuditoriaPorReclamo((prev) => ({ ...prev, [reclamoId]: data.auditoria }));
    }
  }

  async function handleReclamar() {
    setError("");
    setMensaje("");
    const data = await crearReclamo(token, id);
    if (data.success) {
      setMensaje("Reclamo enviado. Un moderador debe aprobarlo.");
      cargar();
    } else {
      setError(data.message);
    }
  }

  async function handleResolver(reclamoId, estado) {
    setError("");
    const data = await resolverReclamo(token, reclamoId, estado);
    if (data.success) {
      cargar();
    } else {
      setError(data.message);
    }
  }

  async function handleCancelar(reclamoId) {
    setError("");
    const data = await cancelarReclamo(token, reclamoId);
    if (data.success) {
      cargar();
    } else {
      setError(data.message);
    }
  }

  async function handleEliminar() {
    if (!confirm("¿Eliminar este objeto? Esta acción no se puede deshacer.")) return;
    const data = await eliminarObjeto(token, id);
    if (data.success) navigate("/objetos");
    else setError(data.message);
  }

  if (cargando) return <p className="text-slate-500 text-sm">Cargando…</p>;
  if (!objeto) return <p className="text-rose-600 text-sm">{error || "Objeto no encontrado."}</p>;

  return (
    <div className="max-w-2xl mx-auto">
      <Link to="/objetos" className="text-sm text-slate-500 hover:text-indigo-600">
        ← Volver al listado
      </Link>

      <div className="mt-3 bg-white rounded-2xl border border-slate-200 p-6">
        <div className="flex items-start justify-between">
          <div>
            <span className="text-xs font-semibold uppercase text-indigo-600">{objeto.tipo}</span>
            <h1 className="text-xl font-bold text-slate-900">{objeto.categoria}</h1>
          </div>
          <span className="text-xs px-2 py-1 rounded-full border bg-slate-50 text-slate-600 border-slate-200">
            {objeto.estado}
          </span>
        </div>

        <p className="mt-3 text-slate-700">{objeto.descripcion}</p>
        <p className="mt-2 text-sm text-slate-400">
          {objeto.ubicacion ? `${objeto.ubicacion} · ` : ""}
          {objeto.fecha_evento}
        </p>

        {error && <p className="mt-4 text-sm text-rose-600">{error}</p>}
        {mensaje && <p className="mt-4 text-sm text-emerald-600">{mensaje}</p>}

        <div className="mt-5 flex gap-2">
          {esDueno && (
            <>
              <Link
                to={`/objetos/${id}/editar`}
                className="px-3 py-1.5 rounded-lg bg-slate-100 text-slate-700 text-sm hover:bg-slate-200"
              >
                Editar
              </Link>
              <button
                onClick={handleEliminar}
                className="px-3 py-1.5 rounded-lg bg-rose-50 text-rose-700 text-sm hover:bg-rose-100"
              >
                Eliminar
              </button>
            </>
          )}

          {!esDueno && objeto.estado === "activo" && !miReclamoPendiente && (
            <button
              onClick={handleReclamar}
              className="px-3 py-1.5 rounded-lg bg-indigo-600 text-white text-sm font-semibold hover:bg-indigo-700"
            >
              Reclamar este objeto
            </button>
          )}
        </div>
      </div>

      {(esDueno || esModerador || reclamos.length > 0) && (
        <div className="mt-6">
          <h2 className="text-sm font-semibold text-slate-700 mb-2">Reclamos</h2>

          {reclamos.length === 0 && (
            <p className="text-sm text-slate-400">Nadie ha reclamado este objeto todavía.</p>
          )}

          <div className="space-y-2">
            {reclamos.map((r) => (
              <div key={r.id} className="bg-white rounded-xl border border-slate-200 p-4">
                <div className="flex items-center justify-between">
                  <span
                    className={`text-xs px-2 py-0.5 rounded-full border ${ESTADO_RECLAMO_STYLES[r.estado]}`}
                  >
                    {r.estado}
                  </span>
                  <span className="text-xs text-slate-400">
                    {new Date(r.created_at).toLocaleString()}
                  </span>
                </div>

                <div className="mt-2 flex gap-2 flex-wrap">
                  {esModerador && r.estado === "pendiente" && (
                    <>
                      <button
                        onClick={() => handleResolver(r.id, "aprobado")}
                        className="px-3 py-1 rounded-lg bg-emerald-600 text-white text-xs font-semibold hover:bg-emerald-700"
                      >
                        Aprobar
                      </button>
                      <button
                        onClick={() => handleResolver(r.id, "rechazado")}
                        className="px-3 py-1 rounded-lg bg-rose-600 text-white text-xs font-semibold hover:bg-rose-700"
                      >
                        Rechazar
                      </button>
                    </>
                  )}

                  {r.reclamado_por === profile?.user_id && r.estado === "pendiente" && (
                    <button
                      onClick={() => handleCancelar(r.id)}
                      className="px-3 py-1 rounded-lg bg-slate-100 text-slate-700 text-xs hover:bg-slate-200"
                    >
                      Cancelar mi reclamo
                    </button>
                  )}

                  {(esModerador || esDueno) && (
                    <button
                      onClick={() => verAuditoria(r.id)}
                      className="px-3 py-1 rounded-lg bg-white border border-slate-200 text-slate-600 text-xs hover:bg-slate-50"
                    >
                      Ver auditoría
                    </button>
                  )}
                </div>

                {auditoriaPorReclamo[r.id] && (
                  <ul className="mt-3 border-t border-slate-100 pt-2 space-y-1">
                    {auditoriaPorReclamo[r.id].map((a) => (
                      <li key={a.id} className="text-xs text-slate-500">
                        <span className="font-medium text-slate-700">{a.accion}</span>{" "}
                        · {new Date(a.created_at).toLocaleString()}
                        {a.nota ? ` · "${a.nota}"` : ""}
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

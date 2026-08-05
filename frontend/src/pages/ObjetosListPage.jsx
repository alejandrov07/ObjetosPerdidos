// src/pages/ObjetosListPage.jsx

import { useEffect, useState, useCallback } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { listarObjetos } from "../services/objetos";

const ESTADO_STYLES = {
  activo: "bg-emerald-50 text-emerald-700 border-emerald-200",
  reclamado: "bg-amber-50 text-amber-700 border-amber-200",
  cerrado: "bg-slate-100 text-slate-600 border-slate-200",
};

export default function ObjetosListPage() {
  const { token } = useAuth();
  const [objetos, setObjetos] = useState([]);
  const [cargando, setCargando] = useState(true);
  const [error, setError] = useState("");
  const [filtroTipo, setFiltroTipo] = useState("");

  const cargar = useCallback(async () => {
    setCargando(true);
    setError("");
    const data = await listarObjetos(token, filtroTipo ? { tipo: filtroTipo } : {});
    if (data.success) {
      setObjetos(data.objetos);
    } else {
      setError(data.message || "No se pudieron cargar los objetos.");
    }
    setCargando(false);
  }, [token, filtroTipo]);

  useEffect(() => {
    cargar();
  }, [cargar]);

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-2xl font-bold text-slate-900">Objetos reportados</h1>
        <Link
          to="/objetos/nuevo"
          className="px-4 py-2 rounded-lg bg-indigo-600 text-white text-sm font-semibold hover:bg-indigo-700"
        >
          + Reportar objeto
        </Link>
      </div>

      <div className="flex gap-2 mb-4">
        {["", "perdido", "encontrado"].map((tipo) => (
          <button
            key={tipo || "todos"}
            onClick={() => setFiltroTipo(tipo)}
            className={`px-3 py-1.5 rounded-full text-sm border ${
              filtroTipo === tipo
                ? "bg-indigo-600 text-white border-indigo-600"
                : "bg-white text-slate-600 border-slate-300"
            }`}
          >
            {tipo === "" ? "Todos" : tipo === "perdido" ? "Perdidos" : "Encontrados"}
          </button>
        ))}
      </div>

      {error && <p className="text-rose-600 text-sm mb-4">{error}</p>}
      {cargando && <p className="text-slate-500 text-sm">Cargando…</p>}

      {!cargando && objetos.length === 0 && (
        <p className="text-slate-500 text-sm">No hay objetos reportados todavía.</p>
      )}

      <div className="grid gap-3 sm:grid-cols-2">
        {objetos.map((obj) => (
          <Link
            key={obj.id}
            to={`/objetos/${obj.id}`}
            className="block bg-white rounded-xl border border-slate-200 p-4 hover:border-indigo-300 hover:shadow-sm transition"
          >
            <div className="flex items-start justify-between">
              <span className="text-xs font-semibold uppercase text-indigo-600">{obj.tipo}</span>
              <span
                className={`text-xs px-2 py-0.5 rounded-full border ${ESTADO_STYLES[obj.estado] || ""}`}
              >
                {obj.estado}
              </span>
            </div>
            <h3 className="mt-2 font-semibold text-slate-900">{obj.categoria}</h3>
            <p className="mt-1 text-sm text-slate-500 line-clamp-2">{obj.descripcion}</p>
            <p className="mt-2 text-xs text-slate-400">
              {obj.ubicacion ? `${obj.ubicacion} · ` : ""}
              {obj.fecha_evento}
            </p>
          </Link>
        ))}
      </div>
    </div>
  );
}

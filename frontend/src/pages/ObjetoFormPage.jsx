// src/pages/ObjetoFormPage.jsx
//
// Una sola página para crear Y editar: si viene :id en la URL, carga el
// objeto existente y hace PUT; si no, hace POST. Evita duplicar el formulario.

import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { obtenerObjeto, crearObjeto, actualizarObjeto } from "../services/objetos";

const CATEGORIAS = ["Electrónica", "Documentos", "Ropa", "Llaves", "Bolsos/Mochilas", "Otro"];

const VACIO = {
  tipo: "perdido",
  categoria: CATEGORIAS[0],
  descripcion: "",
  ubicacion: "",
  fecha_evento: "",
};

export default function ObjetoFormPage() {
  const { token } = useAuth();
  const { id } = useParams();
  const esEdicion = Boolean(id);
  const navigate = useNavigate();

  const [form, setForm] = useState(VACIO);
  const [cargando, setCargando] = useState(esEdicion);
  const [guardando, setGuardando] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!esEdicion) return;
    (async () => {
      const data = await obtenerObjeto(token, id);
      if (data.success) {
        const { tipo, categoria, descripcion, ubicacion, fecha_evento } = data.objeto;
        setForm({ tipo, categoria, descripcion, ubicacion: ubicacion || "", fecha_evento });
      } else {
        setError(data.message || "No se pudo cargar el objeto.");
      }
      setCargando(false);
    })();
  }, [esEdicion, id, token]);

  function actualizarCampo(campo, valor) {
    setForm((f) => ({ ...f, [campo]: valor }));
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setGuardando(true);
    setError("");

    const data = esEdicion
      ? await actualizarObjeto(token, id, form)
      : await crearObjeto(token, form);

    setGuardando(false);

    if (!data.success) {
      setError(data.message || "No se pudo guardar el objeto.");
      return;
    }

    navigate(esEdicion ? `/objetos/${id}` : `/objetos/${data.objeto.id}`);
  }

  if (cargando) return <p className="text-slate-500 text-sm">Cargando…</p>;

  return (
    <div className="max-w-lg mx-auto bg-white rounded-2xl border border-slate-200 p-8">
      <h1 className="text-xl font-bold text-slate-900 mb-6">
        {esEdicion ? "Editar objeto" : "Reportar un objeto"}
      </h1>

      {error && (
        <div className="mb-4 rounded-lg border border-rose-200 bg-rose-50 text-rose-700 text-sm px-3 py-2">
          {error}
        </div>
      )}

      <form onSubmit={handleSubmit} className="space-y-4">
        <div>
          <label className="block text-sm font-medium text-slate-700 mb-1">Tipo</label>
          <div className="flex gap-2">
            {["perdido", "encontrado"].map((t) => (
              <button
                type="button"
                key={t}
                onClick={() => actualizarCampo("tipo", t)}
                className={`flex-1 py-2 rounded-lg border text-sm font-medium ${
                  form.tipo === t
                    ? "bg-indigo-600 text-white border-indigo-600"
                    : "bg-white text-slate-600 border-slate-300"
                }`}
              >
                {t === "perdido" ? "Lo perdí" : "Lo encontré"}
              </button>
            ))}
          </div>
        </div>

        <div>
          <label className="block text-sm font-medium text-slate-700 mb-1">Categoría</label>
          <select
            value={form.categoria}
            onChange={(e) => actualizarCampo("categoria", e.target.value)}
            className="w-full px-3 py-2 rounded-lg border border-slate-300 focus:outline-none focus:ring-2 focus:ring-indigo-500"
          >
            {CATEGORIAS.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="block text-sm font-medium text-slate-700 mb-1">Descripción</label>
          <textarea
            required
            rows={3}
            value={form.descripcion}
            onChange={(e) => actualizarCampo("descripcion", e.target.value)}
            className="w-full px-3 py-2 rounded-lg border border-slate-300 focus:outline-none focus:ring-2 focus:ring-indigo-500"
          />
        </div>

        <div>
          <label className="block text-sm font-medium text-slate-700 mb-1">Ubicación aproximada</label>
          <input
            type="text"
            value={form.ubicacion}
            onChange={(e) => actualizarCampo("ubicacion", e.target.value)}
            placeholder="Ej. Biblioteca, 2do piso"
            className="w-full px-3 py-2 rounded-lg border border-slate-300 focus:outline-none focus:ring-2 focus:ring-indigo-500"
          />
        </div>

        <div>
          <label className="block text-sm font-medium text-slate-700 mb-1">Fecha</label>
          <input
            type="date"
            required
            value={form.fecha_evento}
            onChange={(e) => actualizarCampo("fecha_evento", e.target.value)}
            className="w-full px-3 py-2 rounded-lg border border-slate-300 focus:outline-none focus:ring-2 focus:ring-indigo-500"
          />
        </div>

        <button
          type="submit"
          disabled={guardando}
          className="w-full py-2.5 rounded-lg bg-indigo-600 text-white font-semibold hover:bg-indigo-700 disabled:opacity-60"
        >
          {guardando ? "Guardando…" : esEdicion ? "Guardar cambios" : "Reportar objeto"}
        </button>
      </form>
    </div>
  );
}

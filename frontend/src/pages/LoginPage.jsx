// src/pages/LoginPage.jsx

import { useState } from "react";
import { useNavigate, useSearchParams, Link } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

export default function LoginPage() {
  const { login, loading } = useAuth();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const sesionExpirada = searchParams.get("expired") === "1";
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    const result = await login(email, password);
    if (result.success) {
      navigate("/objetos");
    } else {
      setError(result.message || "Correo o contraseña incorrectos.");
    }
  }

  return (
    <div className="max-w-sm mx-auto bg-white rounded-2xl shadow-sm border border-slate-200 p-8">
      <h1 className="text-xl font-bold text-slate-900 mb-1">Iniciar sesión</h1>
      <p className="text-sm text-slate-500 mb-6">Ingresa para gestionar o reportar objetos</p>

      {sesionExpirada && !error && (
        <div className="mb-4 rounded-lg border border-amber-200 bg-amber-50 text-amber-700 text-sm px-3 py-2">
          Tu sesión expiró. Inicia sesión de nuevo.
        </div>
      )}

      {error && (
        <div className="mb-4 rounded-lg border border-rose-200 bg-rose-50 text-rose-700 text-sm px-3 py-2">
          {error}
        </div>
      )}

      <form onSubmit={handleSubmit} className="space-y-4">
        <div>
          <label className="block text-sm font-medium text-slate-700 mb-1">Correo institucional</label>
          <input
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="tunombre@est.unibe.edu.do"
            className="w-full px-3 py-2 rounded-lg border border-slate-300 focus:outline-none focus:ring-2 focus:ring-indigo-500"
          />
        </div>
        <div>
          <label className="block text-sm font-medium text-slate-700 mb-1">Contraseña</label>
          <input
            type="password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="w-full px-3 py-2 rounded-lg border border-slate-300 focus:outline-none focus:ring-2 focus:ring-indigo-500"
          />
        </div>
        <button
          type="submit"
          disabled={loading}
          className="w-full py-2.5 rounded-lg bg-indigo-600 text-white font-semibold hover:bg-indigo-700 disabled:opacity-60"
        >
          {loading ? "Verificando…" : "Iniciar sesión"}
        </button>
      </form>

      <p className="mt-6 text-center text-sm text-slate-500">
        ¿No tienes una cuenta?{" "}
        <Link to="/registro" className="font-semibold text-indigo-600 hover:underline">
          Regístrate aquí
        </Link>
      </p>
    </div>
  );
}

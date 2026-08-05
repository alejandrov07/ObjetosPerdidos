// src/components/Layout.jsx

import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

export default function Layout({ children }) {
  const { isAuthenticated, profile, logout } = useAuth();
  const navigate = useNavigate();

  function handleLogout() {
    logout();
    navigate("/login");
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="bg-white border-b border-slate-200">
        <div className="max-w-5xl mx-auto px-4 py-3 flex items-center justify-between">
          <Link to="/" className="flex items-center gap-2">
            <span className="font-semibold text-slate-800">Objetos Perdidos y Encontrados</span>
          </Link>

          <nav className="flex items-center gap-4 text-sm">
            {isAuthenticated ? (
              <>
                <Link to="/objetos" className="text-slate-600 hover:text-indigo-600">
                  Objetos
                </Link>
                <Link to="/objetos/nuevo" className="text-slate-600 hover:text-indigo-600">
                  Reportar
                </Link>
                {profile?.email && (
                  <span className="text-slate-400 hidden sm:inline">{profile.email}</span>
                )}
                <button
                  onClick={handleLogout}
                  className="px-3 py-1.5 rounded-lg bg-slate-100 text-slate-700 hover:bg-slate-200"
                >
                  Cerrar sesión
                </button>
              </>
            ) : (
              <>
                <Link to="/login" className="text-slate-600 hover:text-indigo-600">
                  Iniciar sesión
                </Link>
                <Link
                  to="/registro"
                  className="px-3 py-1.5 rounded-lg bg-indigo-600 text-white hover:bg-indigo-700"
                >
                  Regístrate
                </Link>
              </>
            )}
          </nav>
        </div>
      </header>

      <main className="max-w-5xl mx-auto px-4 py-8">{children}</main>
    </div>
  );
}

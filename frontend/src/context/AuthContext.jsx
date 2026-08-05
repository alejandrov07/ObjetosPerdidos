// src/context/AuthContext.jsx
//
// El JWT vive SOLO en memoria (useState), nunca en localStorage — así lo
// pide explícitamente la asignación ("almacenamiento en memoria/contexto,
// nunca hardcodeado"). Consecuencia real, no oculta: si el usuario recarga
// la página, la sesión se pierde y tiene que iniciar sesión de nuevo.
//
// Manejo de expiración: se combina un temporizador (cierra sesión solo
// cuando el token vence, según expires_in) con un respaldo reactivo (si
// CUALQUIER petición recibe un 401 antes de tiempo, también se cierra
// sesión). Uno cubre el caso esperado; el otro cubre lo inesperado.

import { createContext, useContext, useState, useCallback, useRef, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { apiFetch, setUnauthorizedHandler } from "../services/api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [token, setToken] = useState(null);
  const [profile, setProfile] = useState(null);
  const [loading, setLoading] = useState(false);
  const expiryTimer = useRef(null);
  const navigate = useNavigate();

  const clearExpiryTimer = useCallback(() => {
    if (expiryTimer.current) {
      clearTimeout(expiryTimer.current);
      expiryTimer.current = null;
    }
  }, []);

  const logout = useCallback(() => {
    clearExpiryTimer();
    setToken(null);
    setProfile(null);
  }, [clearExpiryTimer]);

  // Respaldo reactivo: cualquier 401 inesperado (token revocado, corrupto,
  // o vencido antes de lo previsto) cierra sesión y redirige con aviso.
  useEffect(() => {
    setUnauthorizedHandler(() => {
      logout();
      navigate("/login?expired=1");
    });
  }, [logout, navigate]);

  const login = useCallback(
    async (email, password) => {
      setLoading(true);
      try {
        const data = await apiFetch("/api/login", {
          method: "POST",
          body: { email, password },
        });
        if (!data.success) {
          return { success: false, message: data.message };
        }

        setToken(data.access_token);

        // Temporizador: cierra sesión exactamente cuando el token vence,
        // según lo que el backend reportó en expires_in (segundos).
        clearExpiryTimer();
        expiryTimer.current = setTimeout(() => {
          logout();
          navigate("/login?expired=1");
        }, data.expires_in * 1000);

        const me = await apiFetch("/api/me", { token: data.access_token });
        if (me.success) setProfile(me.profile);

        return { success: true };
      } finally {
        setLoading(false);
      }
    },
    [clearExpiryTimer, logout, navigate]
  );

  const register = useCallback(async (email, password) => {
    setLoading(true);
    try {
      const data = await apiFetch("/api/register", {
        method: "POST",
        body: { email, password },
      });
      return data;
    } finally {
      setLoading(false);
    }
  }, []);

  // Vuelve a pedir /api/me con el token actual y actualiza profile en
  // memoria. Necesario después de acciones que cambian el perfil desde
  // otra pantalla (ej. auto-promoción a moderador en AdminPage): el rol
  // cambió en la base de datos, pero el JWT sigue siendo el mismo hasta
  // que expire, así que hay que releer el perfil explícitamente en vez de
  // esperar a un nuevo login.
  const refreshProfile = useCallback(async () => {
    if (!token) return;
    const me = await apiFetch("/api/me", { token });
    if (me.success) setProfile(me.profile);
  }, [token]);

  const value = {
    token,
    profile,
    isAuthenticated: Boolean(token),
    loading,
    login,
    register,
    logout,
    refreshProfile,
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth debe usarse dentro de <AuthProvider>");
  return ctx;
}
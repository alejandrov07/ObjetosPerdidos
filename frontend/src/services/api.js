// src/services/api.js
//
// Un único punto que arma cada petición al backend Flask, adjuntando el
// header Authorization cuando hay token. Todas las páginas pasan por aquí
// en vez de llamar a fetch() directamente, para no repetir esta lógica.

const API_URL = import.meta.env.VITE_API_URL || "http://127.0.0.1:5000";

// AuthContext se suscribe aquí para enterarse cuando CUALQUIER petición
// recibe un 401 (token vencido, revocado, o simplemente ausente/corrupto),
// sin que api.js necesite conocer nada de React ni del contexto de auth.
let onUnauthorized = null;
export function setUnauthorizedHandler(handler) {
  onUnauthorized = handler;
}

export async function apiFetch(path, { method = "GET", body, token, extraHeaders } = {}) {
  const headers = { "Content-Type": "application/json", ...extraHeaders };
  if (token) headers["Authorization"] = `Bearer ${token}`;

  const res = await fetch(`${API_URL}${path}`, {
    method,
    headers,
    body: body ? JSON.stringify(body) : undefined,
  });

  // El backend siempre responde JSON, incluso en errores (400/401/403), así
  // que intentamos parsear el cuerpo pase lo que pase antes de decidir qué
  // hacer con el status code.
  let data;
  try {
    data = await res.json();
  } catch {
    data = { success: false, message: "Respuesta inválida del servidor." };
  }

  // Un 401 en CUALQUIER ruta protegida significa "tu sesión ya no es
  // válida" — no importa si expiró, se revocó, o el token venía corrupto.
  // No disparamos esto para /api/login (login fallido también es 401, pero
  // ahí no hay sesión previa que cerrar).
  if (res.status === 401 && path !== "/api/login" && onUnauthorized) {
    onUnauthorized();
  }

  return data;
}
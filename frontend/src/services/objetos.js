// src/services/objetos.js
//
// Funciones específicas para la entidad "objetos". Reciben el token como
// parámetro explícito (no leen el contexto directamente) para que sean
// fáciles de probar de forma aislada.

import { apiFetch } from "./api";

export function listarObjetos(token, filtros = {}) {
  const params = new URLSearchParams(filtros).toString();
  const path = params ? `/api/objetos?${params}` : "/api/objetos";
  return apiFetch(path, { token });
}

export function obtenerObjeto(token, id) {
  return apiFetch(`/api/objetos/${id}`, { token });
}

export function crearObjeto(token, datos) {
  return apiFetch("/api/objetos", { method: "POST", body: datos, token });
}

export function actualizarObjeto(token, id, cambios) {
  return apiFetch(`/api/objetos/${id}`, { method: "PUT", body: cambios, token });
}

export function eliminarObjeto(token, id) {
  return apiFetch(`/api/objetos/${id}`, { method: "DELETE", token });
}

// src/services/reclamos.js

import { apiFetch } from "./api";

export function listarReclamos(token, objetoId) {
  return apiFetch(`/api/reclamos?objeto_id=${objetoId}`, { token });
}

export function crearReclamo(token, objetoId) {
  return apiFetch("/api/reclamos", { method: "POST", body: { objeto_id: objetoId }, token });
}

export function resolverReclamo(token, reclamoId, estado, nota) {
  return apiFetch(`/api/reclamos/${reclamoId}/resolver`, {
    method: "POST",
    body: { estado, nota },
    token,
  });
}

export function cancelarReclamo(token, reclamoId) {
  return apiFetch(`/api/reclamos/${reclamoId}/cancelar`, { method: "POST", token });
}

export function auditoriaReclamo(token, reclamoId) {
  return apiFetch(`/api/reclamos/${reclamoId}/auditoria`, { token });
}

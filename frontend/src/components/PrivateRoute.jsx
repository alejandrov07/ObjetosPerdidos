// src/components/PrivateRoute.jsx
//
// Envuelve las rutas que requieren sesión. Como el token vive solo en
// memoria, esto también significa: si recargas la página estando en una
// ruta protegida, te manda de vuelta a /login (no hay nada que restaurar).

import { Navigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

export default function PrivateRoute({ children }) {
  const { isAuthenticated } = useAuth();
  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }
  return children;
}

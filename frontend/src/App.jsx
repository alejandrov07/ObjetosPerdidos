// src/App.jsx

import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { AuthProvider } from "./context/AuthContext";
import PrivateRoute from "./components/PrivateRoute";
import Layout from "./components/Layout";

import LoginPage from "./pages/LoginPage";
import RegisterPage from "./pages/RegisterPage";
import ObjetosListPage from "./pages/ObjetosListPage";
import ObjetoFormPage from "./pages/ObjetoFormPage";
import ObjetoDetailPage from "./pages/ObjetoDetailPage";

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Layout>
          <Routes>
            <Route path="/" element={<Navigate to="/objetos" replace />} />
            <Route path="/login" element={<LoginPage />} />
            <Route path="/registro" element={<RegisterPage />} />

            <Route
              path="/objetos"
              element={
                <PrivateRoute>
                  <ObjetosListPage />
                </PrivateRoute>
              }
            />
            <Route
              path="/objetos/nuevo"
              element={
                <PrivateRoute>
                  <ObjetoFormPage />
                </PrivateRoute>
              }
            />
            <Route
              path="/objetos/:id/editar"
              element={
                <PrivateRoute>
                  <ObjetoFormPage />
                </PrivateRoute>
              }
            />
            <Route
              path="/objetos/:id"
              element={
                <PrivateRoute>
                  <ObjetoDetailPage />
                </PrivateRoute>
              }
            />
          </Routes>
        </Layout>
      </AuthProvider>
    </BrowserRouter>
  );
}

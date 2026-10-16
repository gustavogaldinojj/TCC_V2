import { Navigate } from "react-router-dom";
import { useAuth } from "../hooks/useAuth";

export default function AdminGuard({ children }: { children: JSX.Element }) {
  const { usuario, carregandoUsuario } = useAuth();

  if (carregandoUsuario) return null;
  if (!usuario || !usuario.is_admin) return <Navigate to="/" replace />;
  return children;
}

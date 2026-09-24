import { Navigate } from "react-router-dom";
import { useRegiao } from "../hooks/useRegiao";

export default function RegiaoGuard({ children }: { children: JSX.Element }) {
  const { regiaoEscolhida } = useRegiao();
  if (!regiaoEscolhida) return <Navigate to="/escolher-regiao" replace />;
  return children;
}

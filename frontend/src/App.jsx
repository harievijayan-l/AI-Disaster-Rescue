import { BrowserRouter } from "react-router-dom";
import { AuthProvider } from "./auth";
import { AppRoutes } from "./routes/AppRoutes";

export { AppRoutes };

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </BrowserRouter>
  );
}

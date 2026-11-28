import AuthProvider from "./auth/AuthProvider.jsx";
import AppRouter from "./router/AppRouter.jsx";

export default function App() {
  return (
    <AuthProvider>
      <AppRouter />
    </AuthProvider>
  );
}

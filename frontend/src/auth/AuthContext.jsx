import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import {
  fetchCurrentUser,
  loginUser,
  logoutUser,
  registerUser,
} from "../services/authService";
import {
  clearCsrfToken,
  setCsrfToken,
  setSessionExpiredHandler,
} from "../services/apiClient";

const AuthContext = createContext(null);

export const ROLE_DASHBOARD_PATHS = {
  ADMIN: "/admin",
  OFFICER: "/officer",
  RESCUE_MEMBER: "/rescue",
  CITIZEN: "/citizen",
};

export function getDashboardPathForRole(role) {
  return ROLE_DASHBOARD_PATHS[role] || "/login";
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [permissions, setPermissions] = useState([]);
  const [authLoading, setAuthLoading] = useState(true);
  const [sessionNotice, setSessionNotice] = useState("");
  const hadAuthenticatedUserRef = useRef(false);

  const applySession = useCallback((sessionPayload) => {
    if (!sessionPayload?.user) {
      setUser(null);
      setPermissions([]);
      hadAuthenticatedUserRef.current = false;
      return null;
    }
    setUser(sessionPayload.user);
    setPermissions(Array.isArray(sessionPayload.permissions) ? sessionPayload.permissions : []);
    hadAuthenticatedUserRef.current = true;
    setSessionNotice("");
    if (sessionPayload.csrf_token) {
      setCsrfToken(sessionPayload.csrf_token);
    }
    return sessionPayload;
  }, []);

  useEffect(() => {
    setSessionExpiredHandler((message) => {
      const wasSignedIn = hadAuthenticatedUserRef.current;
      hadAuthenticatedUserRef.current = false;
      setUser(null);
      setPermissions([]);
      clearCsrfToken();
      if (wasSignedIn && message) {
        setSessionNotice(message);
      }
    });
    return () => setSessionExpiredHandler(null);
  }, []);

  const refreshSession = useCallback(async () => {
    setAuthLoading(true);
    try {
      const sessionPayload = await fetchCurrentUser();
      return applySession(sessionPayload);
    } catch {
      setUser(null);
      setPermissions([]);
      hadAuthenticatedUserRef.current = false;
      clearCsrfToken();
      return null;
    } finally {
      setAuthLoading(false);
    }
  }, [applySession]);

  useEffect(() => {
    refreshSession();
  }, [refreshSession]);

  const login = useCallback(
    async ({ email, password }) => {
      setSessionNotice("");
      const sessionPayload = await loginUser({ email, password });
      return applySession(sessionPayload);
    },
    [applySession]
  );

  const register = useCallback(
    async ({ full_name, email, password, role }) => {
      setSessionNotice("");
      const sessionPayload = await registerUser({ full_name, email, password, role });
      return applySession(sessionPayload);
    },
    [applySession]
  );

  const logout = useCallback(async () => {
    try {
      await logoutUser();
    } finally {
      hadAuthenticatedUserRef.current = false;
      setUser(null);
      setPermissions([]);
      setSessionNotice("");
      clearCsrfToken();
    }
  }, []);

  return (
    <AuthContext.Provider
      value={{
        user,
        permissions,
        authLoading,
        sessionNotice,
        clearSessionNotice: () => setSessionNotice(""),
        login,
        register,
        logout,
        refreshSession,
        getDashboardPathForRole,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside an AuthProvider");
  }
  return ctx;
}

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { Navigate, Outlet, useLocation } from "react-router";

import { ApiError, apiRequest, type RequestOptions } from "./api";

export type User = { id: string; email: string; role: "user" | "admin" };
type Session = { token: string; user: User };
type TokenResponse = { access_token: string; token_type: string; user: User };

const STORAGE_KEY = "event-booking.session";

/** When the token expires, in epoch milliseconds. The signature is the server's business. */
function tokenExpiry(token: string): number | null {
  try {
    const payload = token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/");
    const { exp } = JSON.parse(atob(payload));
    return typeof exp === "number" ? exp * 1000 : null;
  } catch {
    return null;
  }
}

function isUsable(session: Session): boolean {
  const expiry = tokenExpiry(session.token);
  return expiry !== null && expiry > Date.now();
}

function loadSession(): Session | null {
  try {
    const session = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? "null") as Session | null;
    if (session?.token && session.user && isUsable(session)) return session;
  } catch {
    // Unreadable data is treated like no session at all.
  }
  localStorage.removeItem(STORAGE_KEY);
  return null;
}

/** An API call made as the logged-in user. */
export type AuthedRequest = <T>(
  path: string,
  options?: Omit<RequestOptions, "token">,
) => Promise<T>;

type AuthContextValue = {
  user: User | null;
  token: string | null;
  request: AuthedRequest;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string) => Promise<void>;
  logout: () => void;
};

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<Session | null>(loadSession);

  const logout = useCallback(() => {
    localStorage.removeItem(STORAGE_KEY);
    setSession(null);
  }, []);

  const start = useCallback(async (path: string, email: string, password: string) => {
    const response = await apiRequest<TokenResponse>(path, {
      method: "POST",
      body: { email, password },
    });
    const next = { token: response.access_token, user: response.user };
    localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
    setSession(next);
  }, []);

  const token = session?.token ?? null;
  const request = useCallback<AuthedRequest>(
    async (path, options = {}) => {
      try {
        return await apiRequest(path, { ...options, token });
      } catch (error) {
        // The server no longer accepts this session (expired or revoked).
        if (error instanceof ApiError && error.status === 401) logout();
        throw error;
      }
    },
    [token, logout],
  );

  // Log out by itself when the token expires (tokens last one hour).
  useEffect(() => {
    const expiry = session && tokenExpiry(session.token);
    if (!expiry) return;
    const timer = setTimeout(logout, Math.max(expiry - Date.now(), 0));
    return () => clearTimeout(timer);
  }, [session, logout]);

  const value = useMemo<AuthContextValue>(
    () => ({
      user: session?.user ?? null,
      token,
      request,
      login: (email, password) => start("/auth/login", email, password),
      register: (email, password) => start("/auth/register", email, password),
      logout,
    }),
    [session, token, request, start, logout],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const value = useContext(AuthContext);
  if (!value) throw new Error("useAuth must be used inside AuthProvider");
  return value;
}

export type FromState = { from?: { pathname: string; search?: string } } | null;

/** Layout route: logged-out visitors go to /login, remembering where they were headed. */
export function RequireAuth() {
  const { user } = useAuth();
  const location = useLocation();
  if (!user) return <Navigate to="/login" replace state={{ from: location }} />;
  return <Outlet />;
}

/** Layout route: only admins get through; everyone else goes to the events page. */
export function RequireAdmin() {
  const { user } = useAuth();
  if (user?.role !== "admin") return <Navigate to="/" replace />;
  return <Outlet />;
}

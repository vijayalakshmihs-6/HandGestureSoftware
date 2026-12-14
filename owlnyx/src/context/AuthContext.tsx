import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import { ApiError, api, type User } from '@/services/api';

interface AuthContextValue {
  user: User | null;
  loading: boolean;
  error: string | null;
  login: (email: string, password: string) => Promise<void>;
  register: (name: string, email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  /** Replace the signed-in user's details after the account was edited. */
  updateUser: (user: User) => void;
  /** Forget the user locally after the session ended on the server, such as after deleting the account. */
  signedOut: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    api.me()
      .then((authenticatedUser) => {
        if (active) setUser(authenticatedUser);
      })
      .catch((cause: unknown) => {
        if (!active) return;
        if (cause instanceof ApiError && cause.status === 401) {
          setUser(null);
        } else {
          setError(cause instanceof Error ? cause.message : 'The backend could not be reached.');
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const authenticatedUser = await api.login(email, password);
    setUser(authenticatedUser);
    setError(null);
  }, []);

  const register = useCallback(async (name: string, email: string, password: string) => {
    const authenticatedUser = await api.register(name, email, password);
    setUser(authenticatedUser);
    setError(null);
  }, []);

  const logout = useCallback(async () => {
    try {
      await api.logout();
    } finally {
      setUser(null);
    }
  }, []);

  const updateUser = useCallback((next: User) => setUser(next), []);
  const signedOut = useCallback(() => setUser(null), []);

  const value = useMemo(
    () => ({ user, loading, error, login, register, logout, updateUser, signedOut }),
    [user, loading, error, login, register, logout, updateUser, signedOut],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (context === null) throw new Error('useAuth must be used within AuthProvider.');
  return context;
}

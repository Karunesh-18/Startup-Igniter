import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import { Navigate, useLocation } from 'react-router-dom';
import { Loader2 } from 'lucide-react';
import type { Session, User } from '@supabase/supabase-js';
import { supabase } from './supabase';

/** Offline demo login (backend DEMO_LOGIN=true). Token is signed by the API; the user below is display-only. */
export const demoLoginEnabled = import.meta.env.VITE_DEMO_LOGIN === 'true';
const DEMO_KEY = 'si-demo-token';
export const getDemoToken = (): string | null => (demoLoginEnabled ? localStorage.getItem(DEMO_KEY) : null);

interface AuthState {
  user: User | null;
  session: Session | null;
  loading: boolean;
  signOut: () => Promise<void>;
  demoSignIn: () => Promise<void>;
}

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<Session | null>(null);
  const [demoToken, setDemoToken] = useState<string | null>(getDemoToken);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    supabase.auth.getSession().then(({ data }) => {
      setSession(data.session);
      setLoading(false);
    }).catch(() => setLoading(false));
    const { data } = supabase.auth.onAuthStateChange((_event, next) => setSession(next));
    return () => data.subscription.unsubscribe();
  }, []);

  const value = useMemo<AuthState>(() => {
    const demoUser = demoToken ? ({ id: 'demo', email: 'demo@startupigniter.dev' } as User) : null;
    return {
      user: session?.user ?? demoUser,
      session,
      loading,
      signOut: async () => {
        localStorage.removeItem(DEMO_KEY);
        setDemoToken(null);
        await supabase.auth.signOut().catch(() => undefined);
      },
      demoSignIn: async () => {
        const base = ((import.meta.env.VITE_API_BASE_URL as string | undefined) ?? 'http://localhost:47000').replace(/\/$/, '');
        const res = await fetch(`${base}/api/v1/auth/demo`, { method: 'POST' });
        if (!res.ok) throw new Error(`Demo login failed (${res.status}). Is the backend running with DEMO_LOGIN=true?`);
        const { access_token } = (await res.json()) as { access_token: string };
        localStorage.setItem(DEMO_KEY, access_token);
        setDemoToken(access_token);
      },
    };
  }, [session, demoToken, loading]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside <AuthProvider>');
  return ctx;
}

/** Route guard: sends signed-out visitors to /login and brings them back afterwards. */
export function RequireAuth({ children }: { children: ReactNode }) {
  const { user, loading } = useAuth();
  const location = useLocation();
  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-void">
        <Loader2 className="h-6 w-6 animate-spin text-electric" aria-label="Loading" />
      </div>
    );
  }
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />;
  return <>{children}</>;
}

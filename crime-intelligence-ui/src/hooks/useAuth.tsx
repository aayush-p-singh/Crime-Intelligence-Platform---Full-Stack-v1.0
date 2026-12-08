import { createContext, useContext, useEffect, useState, useCallback, type ReactNode } from "react";
import type { Session, User } from "@supabase/supabase-js";
import { supabase } from "../lib/supabase";

interface AuthContextValue {
  /** Current Supabase session (null while loading or when signed out) */
  session: Session | null;
  /** Convenience accessor — null when not signed in */
  user: User | null;
  /** True until the initial session has been resolved from storage */
  isLoading: boolean;
  /** Kick off the Google OAuth redirect flow */
  signInWithGoogle: () => Promise<void>;
  /** Sign the user out and clear the persisted session */
  signOut: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<Session | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    if (!supabase) {
      setIsLoading(false);
      return;
    }
    // 1. Hydrate the session from localStorage / URL hash (OAuth redirect)
    supabase.auth
      .getSession()
      .then(({ data: { session: existingSession } }) => {
        setSession(existingSession);
        setIsLoading(false);
      })
      .catch(() => {
        setSession(null);
        setIsLoading(false);
      });

    // 2. React to future auth state changes (sign-in, sign-out, token refresh)
    const {
      data: { subscription },
    } = supabase.auth.onAuthStateChange((_event, newSession) => {
      setSession(newSession);
    });

    return () => subscription.unsubscribe();
  }, []);

  useEffect(() => {
    const expired = () => {
      setSession(null);
      if (window.location.pathname !== "/login") {
        sessionStorage.setItem("crime-intel:returnTo", window.location.pathname);
        window.location.assign("/login");
      }
    };
    window.addEventListener("crime-intel:auth-required", expired);
    return () => window.removeEventListener("crime-intel:auth-required", expired);
  }, []);

  const signInWithGoogle = useCallback(async () => {
    if (!supabase) throw new Error("Google sign-in is not configured on this environment.");
    const { error } = await supabase.auth.signInWithOAuth({
      provider: "google",
      options: {
        // After Google consent, Supabase redirects back to the app origin.
        // The Supabase client picks up the token from the URL hash automatically.
        redirectTo: `${window.location.origin}/home`,
      },
    });
    if (error) throw error;
  }, []);

  const signOut = useCallback(async () => {
    if (!supabase) return;
    const { error } = await supabase.auth.signOut();
    if (error) throw error;
  }, []);

  return (
    <AuthContext.Provider
      value={{
        session,
        user: session?.user ?? null,
        isLoading,
        signInWithGoogle,
        signOut,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (ctx === undefined) {
    throw new Error("useAuth must be used within an <AuthProvider>");
  }
  return ctx;
}

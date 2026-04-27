import { createContext, useContext, useEffect, useState, type ReactNode } from "react";

export interface CurrentUser {
  id: string;
  username: string;
  role: "operator" | "reviewer";
  display_name: string;
}

interface IdentityState {
  user: CurrentUser | null;
  loading: boolean;
  refresh: () => Promise<void>;
  actAs: (username: string) => Promise<void>;
  logout: () => Promise<void>;
}

const IdentityContext = createContext<IdentityState | null>(null);

async function fetchMe(): Promise<CurrentUser | null> {
  const res = await fetch("/api/identity/me", { credentials: "include" });
  if (res.status === 401) return null;
  if (!res.ok) throw new Error(`fetchMe failed: ${res.status}`);
  return (await res.json()) as CurrentUser;
}

export function IdentityProvider({ children }: { children: ReactNode }): JSX.Element {
  const [user, setUser] = useState<CurrentUser | null>(null);
  const [loading, setLoading] = useState(true);

  const refresh = async (): Promise<void> => {
    setLoading(true);
    try {
      setUser(await fetchMe());
    } finally {
      setLoading(false);
    }
  };

  const actAs = async (username: string): Promise<void> => {
    const res = await fetch("/api/identity/act-as", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      body: JSON.stringify({ username }),
    });
    if (!res.ok) throw new Error(`actAs failed: ${res.status}`);
    setUser((await res.json()) as CurrentUser);
  };

  const logout = async (): Promise<void> => {
    await fetch("/api/identity/logout", { method: "POST", credentials: "include" });
    setUser(null);
  };

  useEffect(() => {
    void refresh();
  }, []);

  return (
    <IdentityContext.Provider value={{ user, loading, refresh, actAs, logout }}>
      {children}
    </IdentityContext.Provider>
  );
}

export function useIdentity(): IdentityState {
  const ctx = useContext(IdentityContext);
  if (!ctx) throw new Error("useIdentity must be used inside IdentityProvider");
  return ctx;
}

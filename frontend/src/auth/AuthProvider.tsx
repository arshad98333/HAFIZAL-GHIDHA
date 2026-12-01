import { Auth0Provider, useAuth0 } from "@auth0/auth0-react";
import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { api, setTokenProvider } from "../api/client";
import { demoTokenProvider } from "./demo";

type Config = { mode: "legacy" | "auth0"; domain: string; audience: string; client_id: string; public_demo: boolean };
type Identity = { actor_type: string; permissions: string[]; workspaces: string[] };
type Session = {
  mode: "loading" | "unavailable" | "demo" | Config["mode"];
  loading: boolean; authenticated: boolean; identity: Identity | null; error: string | null;
  login: () => Promise<void>; logout: () => void;
};
const empty: Session = {
  mode: "loading", loading: true, authenticated: false, identity: null, error: null,
  login: async () => {}, logout: () => {},
};
const Context = createContext<Session>(empty);
const scopes = "openid profile approve:cases signoff:cases ask:compliance explain:scenarios export:reports workspace:qa workspace:transport workspace:business workspace:training";

export function RuntimeAuthProvider({ children }: { children: ReactNode }) {
  const [config, setConfig] = useState<Config | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    const controller = new AbortController();
    fetch(`${api.baseUrl}/auth/config`, { signal: controller.signal })
      .then(async (response) => {
        if (!response.ok) throw new Error("Authentication configuration is unavailable.");
        const data: Config = await response.json();
        if (!["auth0", "legacy"].includes(data.mode)) throw new Error("Authentication configuration is invalid.");
        setConfig(data);
      })
      .catch((err: Error) => { if (err.name !== "AbortError") setError(err.message); });
    return () => controller.abort();
  }, []);
  if (config?.mode === "auth0") {
    return <Auth0Provider domain={config.domain} clientId={config.client_id} cacheLocation="memory"
      authorizationParams={{ redirect_uri: `${window.location.origin}/auth/callback`, audience: config.audience, scope: scopes }}
      onRedirectCallback={(state) => {
        const returnTo = state?.returnTo;
        const target = typeof returnTo === "string" && ["/", "/ask", "/simulation", "/liveops", "/workspaces", "/architecture", "/cases"].includes(returnTo) ? returnTo : "/workspaces";
        window.history.replaceState({}, document.title, target);
        window.dispatchEvent(new PopStateEvent("popstate"));
      }}>
      <Auth0Session>{children}</Auth0Session>
    </Auth0Provider>;
  }
  if (config?.public_demo) return <DemoSession>{children}</DemoSession>;
  return <Context.Provider value={{ ...empty, mode: config?.mode ?? (error ? "unavailable" : "loading"), loading: !config && !error, error }}>
    {children}
  </Context.Provider>;
}

function DemoSession({ children }: { children: ReactNode }) {
  const [identity, setIdentity] = useState<Identity | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    setTokenProvider(demoTokenProvider(api.baseUrl));
    api.identity().then((value) => { if (active) setIdentity(value); })
      .catch(() => { if (active) setError("Demo access is temporarily unavailable. Please retry."); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; setTokenProvider(null); };
  }, [attempt]);
  return <Context.Provider value={{ mode: "demo", identity, error, loading, authenticated: !!identity,
    login: async () => setAttempt(value => value + 1), logout: () => {},
  }}>{children}</Context.Provider>;
}

function Auth0Session({ children }: { children: ReactNode }) {
  const { isLoading, isAuthenticated, getAccessTokenSilently, loginWithRedirect, logout, error } = useAuth0();
  const [identity, setIdentity] = useState<Identity | null>(null);
  const [failure, setFailure] = useState<string | null>(null);
  const [checking, setChecking] = useState(false);
  useEffect(() => {
    let active = true;
    setTokenProvider(async () => {
      if (!isAuthenticated) return "";
      const token = await getAccessTokenSilently();
      if (!token) throw new Error("Please sign in again to continue.");
      return token;
    });
    setIdentity(null);
    setFailure(null);
    setChecking(isAuthenticated);
    if (isAuthenticated) {
      api.identity().then((data) => { if (active) setIdentity(data); })
        .catch(() => { if (active) setFailure("Your access could not be verified. Please sign in again."); })
        .finally(() => { if (active) setChecking(false); });
    }
    return () => { active = false; setTokenProvider(null); };
  }, [getAccessTokenSilently, isAuthenticated]);
  const login = async () => {
    try {
      setFailure(null);
      await loginWithRedirect({ appState: { returnTo: window.location.pathname === "/auth/callback" ? "/workspaces" : window.location.pathname } });
    } catch { setFailure("Sign-in could not be started. Please retry."); }
  };
  return <Context.Provider value={{ mode: "auth0", loading: isLoading || checking, authenticated: isAuthenticated, identity,
    error: failure || (error ? "Sign-in was not completed. Please try again." : null), login,
    logout: () => { setTokenProvider(null); void logout({ logoutParams: { returnTo: window.location.origin } }); },
  }}>{children}</Context.Provider>;
}

export const useSession = () => useContext(Context);

export function AuthCallbackPage() {
  const session = useSession();
  return <section className="mx-auto max-w-3xl px-4 py-16">
    <h1 className="text-3xl font-semibold text-gcc-navy">Completing sign-in</h1>
    <p className="mt-4" role="status">{session.error || "Verifying your account and permissions…"}</p>
    {session.error && <button className="btn-primary mt-6" onClick={() => void session.login()}>Try sign-in again</button>}
  </section>;
}

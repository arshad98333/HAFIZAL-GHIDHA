import { useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { setAccessToken } from "../api/client";
import { useI18n } from "../i18n/context";
import { useSession } from "./AuthProvider";

export function AccessBar() {
  const { t, lang } = useI18n();
  const session = useSession();
  const { pathname } = useLocation();
  return <div className="mx-auto max-w-6xl px-4 pt-4 text-sm text-slate-600">
    <p>{t("access.advisory")}</p>
    {session.mode === "legacy" ? (["/ask", "/liveops", "/cases"].includes(pathname) && <LegacyAccess />) : <div className="mt-3 flex flex-wrap items-center gap-3">
      {session.loading ? <span role="status">{lang === "ar" ? "جارٍ التحقق من الوصول…" : "Checking access…"}</span> : <>
        {session.authenticated ? <>
          <Link to="/workspaces" className="font-semibold text-gcc-navy underline underline-offset-4">{lang === "ar" ? "مساحة عملي" : "My workspace"}</Link>
          <button onClick={session.logout}>{lang === "ar" ? "تسجيل الخروج" : "Sign out"}</button>
        </> : <button className="btn-primary" disabled={session.mode !== "auth0"} onClick={() => void session.login()}>
          {lang === "ar" ? "تسجيل الدخول" : "Sign in"}
        </button>}
        <Link to="/workspaces" className="underline underline-offset-4">{lang === "ar" ? "الوصول حسب الدور" : "Roles and access"}</Link>
      </>}
      {session.error && <span role="alert" className="text-red-700">{session.error}</span>}
    </div>}
  </div>;
}

function LegacyAccess() {
  const { t } = useI18n();
  const [token, setToken] = useState("");
  const [connected, setConnected] = useState(false);
  return <form className="mt-3 flex flex-wrap items-center gap-2" onSubmit={(event) => {
    event.preventDefault(); setAccessToken(token); setConnected(Boolean(token.trim())); setToken("");
  }}>
    <label htmlFor="access-token">{t("access.label")}</label>
    <input id="access-token" type="password" autoComplete="off" value={token} onChange={(event) => setToken(event.target.value)}
      maxLength={512} className="rounded border border-slate-300 px-2 py-1" />
    <button type="submit" className="rounded bg-gcc-navy px-3 py-1 text-white">{t("access.apply")}</button>
    {connected && <button type="button" onClick={() => { setAccessToken(""); setConnected(false); }}>{t("access.clear")}</button>}
    <span role="status">{connected ? t("access.set") : t("access.hint")}</span>
  </form>;
}

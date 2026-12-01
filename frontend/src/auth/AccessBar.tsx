import { Link, useLocation } from "react-router-dom";
import { useI18n } from "../i18n/context";
import { useSession } from "./AuthProvider";

export function AccessBar() {
  const { t, lang } = useI18n();
  const session = useSession();
  const { pathname } = useLocation();
  return <div className="mx-auto max-w-6xl px-4 pt-4 text-sm text-slate-600">
    <p>{t("access.advisory")}</p>
    {session.mode === "demo" ? <>
      {session.loading && <p role="status" className="mt-2">{lang === "ar" ? "جارٍ تجهيز التجربة…" : "Preparing demo access…"}</p>}
      {session.error && <div className="mt-2 flex items-center gap-3"><p role="alert">{lang === "ar" ? "التجربة غير متاحة مؤقتاً." : session.error}</p><button className="btn-secondary" onClick={() => void session.login()}>{lang === "ar" ? "إعادة المحاولة" : "Retry"}</button></div>}
      {pathname === "/cases" && !session.loading && !session.error && <p className="mt-2">{lang === "ar" ? "الحالات التجريبية خاصة بهذه الزيارة. تحديث الصفحة يبدأ زيارة جديدة. تتطلب الموافقات حساباً باسم المراجع." : "Demo cases are private to this visit. Refreshing starts a new visit. Approvals require a named reviewer account."}</p>}
    </> : session.mode === "legacy" ? null : <div className="mt-3 flex flex-wrap items-center gap-3">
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

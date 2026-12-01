import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { useI18n } from "../i18n/context";
import { useSession } from "./AuthProvider";

export function RequirePermission({ permission, children }: { permission: string; children: ReactNode }) {
  const session = useSession();
  const { lang } = useI18n();
  if (session.identity?.permissions.includes(permission)) return <>{children}</>;
  const ar = lang === "ar";
  return <section className="mx-auto max-w-3xl px-4 py-16">
    <h1 className="text-3xl font-semibold text-gcc-navy">{ar ? "الوصول إلى الاستشارات" : "Advisory access"}</h1>
    {session.loading ? <p className="mt-4">{ar ? "جارٍ التحقق من الوصول…" : "Checking your permissions…"}</p> : <>
      <p className="mt-4">{session.error || (session.authenticated
        ? (ar ? "حسابك لا يملك صلاحية الاستشارات. تواصل مع مسؤول الوصول." : "Your account does not have advisory permission. Contact your access administrator.")
        : session.mode === "legacy" ? (ar ? "الوصول التجريبي غير متاح حالياً." : "Demo access is not enabled on this deployment.")
        : (ar ? "سجل الدخول بحساب مخوّل لطلب الاستشارات." : "Sign in with an authorized account to request an advisory."))}</p>
      {!session.authenticated && session.mode === "auth0" && <button className="btn-primary mt-6" onClick={() => void session.login()}>{ar ? "تسجيل الدخول للاستشارات" : "Sign in for advisory access"}</button>}
      <Link to="/simulation" className="mt-6 block font-semibold text-gcc-teal underline underline-offset-4">{ar ? "جرّب المحاكاة العامة" : "Try the public simulation"}</Link>
    </>}
  </section>;
}

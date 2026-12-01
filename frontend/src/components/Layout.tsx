import { Suspense } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router-dom";
import { AccessBar } from "../auth/AccessBar";
import { useI18n } from "../i18n/context";
import { PageBoundary } from "./PageBoundary";

export function Layout() {
  const { t, lang, setLang, dir } = useI18n();
  const location = useLocation();
  const navClass = ({ isActive }: { isActive: boolean }) =>
    `text-sm font-medium transition ${isActive ? "text-gcc-navy" : "text-slate-600 hover:text-gcc-navy"}`;

  return (
    <div className="min-h-screen" dir={dir}>
      <a className="skip-link" href="#main-content">{lang === "ar" ? "انتقل إلى المحتوى" : "Skip to content"}</a>
      <header className="border-b border-slate-200/80 bg-white">
        <div className="mx-auto flex max-w-6xl items-center flex-wrap justify-between gap-4 px-4 py-4">
          <Link to="/" className="flex items-center gap-2">
            <span className="flex h-9 w-9 items-center justify-center rounded bg-gcc-navy text-sm font-bold text-white">
              HG
            </span>
            <span className="hidden font-semibold text-gcc-navy sm:block">Hafizal Ghidha</span>
          </Link>
          <nav className="workspace-nav" aria-label={lang === "ar" ? "التنقل الرئيسي" : "Main navigation"}>
            <NavLink to="/" className={navClass} end>
              {t("nav.home")}
            </NavLink>
            <NavLink to="/simulation" className={navClass}>
              {t("nav.simulation")}
            </NavLink>
            <NavLink to="/ask" className={navClass}>
              {t("nav.ask")}
            </NavLink>
            <NavLink to="/liveops" className={navClass}>
              {t("nav.liveops")}
            </NavLink>
            <NavLink to="/cases" className={navClass}>{lang === "ar" ? "الحالات" : "Cases"}</NavLink>
            <NavLink to="/architecture" className={navClass}>{lang === "ar" ? "بنية النظام" : "Architecture"}</NavLink>
          </nav>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setLang("en")}
              className={`rounded px-2 py-1 text-xs font-semibold ${lang === "en" ? "bg-gcc-navy text-white" : "text-slate-500"}`}
            >
              EN
            </button>
            <button
              type="button"
              onClick={() => setLang("ar")}
              className={`rounded px-2 py-1 text-xs font-semibold ${lang === "ar" ? "bg-gcc-navy text-white" : "text-slate-500"}`}
            >
              عربي
            </button>
          </div>
        </div>
      </header>
      <AccessBar />
      <main id="main-content" tabIndex={-1}>
        <PageBoundary key={location.pathname} ar={lang === "ar"}>
          <Suspense fallback={<p role="status" className="mx-auto max-w-6xl px-4 py-10">{t("common.loading")}</p>}>
            <Outlet />
          </Suspense>
        </PageBoundary>
      </main>
      <footer className="mt-16 border-t border-slate-200 bg-white py-8 text-center text-sm text-slate-600">
        Hafizal Ghidha. {t("landing.jurisdictions")}
      </footer>
    </div>
  );
}

import { usePageMeta } from "../hooks/usePageMeta";
import { Link } from "react-router-dom";
import { useI18n } from "../i18n/context";

const values = ["value1", "value2", "value3", "value4"] as const;

export function LandingPage() {
  const { t } = useI18n();
  usePageMeta(t("landing.seoTitle"), t("landing.seoDesc"));

  return (
    <>
      <section className="bg-gcc-navy text-white">
        <div className="mx-auto max-w-6xl px-4 py-12 sm:py-16">
          <h1 className="max-w-3xl text-4xl font-bold leading-tight tracking-tight sm:text-5xl lg:text-6xl">
            {t("landing.title")}
          </h1>
          <p className="mt-6 max-w-2xl text-lg text-white/85 sm:text-xl">{t("landing.subtitle")}</p>
          <div className="mt-10 flex flex-wrap gap-4">
            <Link to="/ask" className="btn-primary bg-white text-gcc-navy hover:bg-gcc-sand">
              {t("landing.ctaPrimary")}
            </Link>
            <Link to="/simulation" className="btn-secondary border-white/30 bg-transparent text-white hover:bg-white/10">
              {t("landing.ctaSimulation")}
            </Link>
          </div>
          <p className="mt-8 text-sm text-white/80">{t("landing.jurisdictions")}</p>
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-4 py-10">
        <h2 className="text-2xl font-bold text-gcc-navy">{t("landing.valueTitle")}</h2>
        <div className="mt-6 divide-y divide-slate-200">
          {values.map((v) => (
            <article key={v} className="grid gap-2 py-5 sm:grid-cols-[15rem_1fr] sm:gap-8">
              <h3 className="text-lg font-semibold text-gcc-navy">{t(`landing.${v}Title`)}</h3>
              <p className="text-slate-600 leading-relaxed">{t(`landing.${v}Body`)}</p>
            </article>
          ))}
        </div>
      </section>

    </>
  );
}

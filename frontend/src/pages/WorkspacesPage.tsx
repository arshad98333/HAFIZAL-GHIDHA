import { Link } from "react-router-dom";
import { useSession } from "../auth/AuthProvider";
import { usePageMeta } from "../hooks/usePageMeta";
import { useI18n } from "../i18n/context";

const roles = [
  { id: "qa", title: "QA officers", ar: "مسؤولو ضمان الجودة", detail: "Warehouses and distribution centres. Review temperature excursions, partial thawing, missing readings and expiry issues.", capabilities: "Compliance questions, scenario explanations and PDF reports.", path: "/ask" },
  { id: "transport", title: "Transport supervisors", ar: "مشرفو النقل المبرد", detail: "Refrigerated fleets. Review shipment scenarios and understand when goods need a hold or escalation.", capabilities: "Scenario explanations, compliance questions and PDF reports.", path: "/liveops" },
  { id: "business", title: "Importers, distributors and retailers", ar: "المستوردون والموزعون وتجار التجزئة", detail: "Food businesses. Ask about the loaded rules and share advisory reports with your quality team.", capabilities: "Compliance questions and PDF reports.", path: "/ask" },
  { id: "training", title: "Training teams", ar: "فرق التدريب", detail: "Practise decisions with synthetic shipments and inspect the deterministic rules behind each outcome.", capabilities: "Simulation and synthetic scenario previews. No paid AI access.", path: "/simulation" },
];

export function WorkspacesPage() {
  const session = useSession();
  const { lang } = useI18n();
  usePageMeta("Roles and workspaces | GCC Cold-Chain", "Access for quality, transport, food businesses and training teams.");
  return <section className="mx-auto max-w-6xl px-4 py-12 sm:py-16">
    <h1 className="text-3xl font-semibold text-gcc-navy sm:text-4xl">{lang === "ar" ? "مساحات العمل والصلاحيات" : "A workspace for your responsibilities"}</h1>
    <p className="mt-4 max-w-3xl text-lg text-slate-600">{session.mode === "demo" ? "Demo advice and draft cases are available now. Named workspaces and approvals need an administrator-assigned account." : "Sign in with your own account. Your administrator assigns your role; choosing a workspace here does not change your permissions."}</p>
    {session.mode === "auth0" && session.authenticated && !session.loading && !session.identity?.workspaces.length && <p role="status" className="mt-6 rounded border border-amber-300 bg-amber-50 p-4">
      You are signed in, but no workspace has been assigned. Ask your tenant administrator to assign one of the roles below. The public simulator remains available.
    </p>}
    <div className="mt-10 divide-y divide-slate-300 border-y border-slate-300">
      {roles.map((role) => {
        const assigned = session.identity?.workspaces.includes(role.id);
        return <article key={role.id} className="grid gap-5 py-8 md:grid-cols-[1fr_2fr_auto] md:items-start">
          <h2 className="text-xl font-semibold text-gcc-navy">{lang === "ar" ? role.ar : role.title}</h2>
          <div><p className="text-slate-700">{role.detail}</p><p className="mt-2 text-sm text-slate-500">{role.capabilities}</p></div>
          {assigned || role.id === "training" ? <Link to={role.path} className="btn-secondary">{assigned ? "Open workspace" : "Try simulation"}</Link>
            : session.authenticated ? <span className="text-sm text-slate-500">Not assigned</span>
            : <button className="btn-secondary" disabled={session.mode !== "auth0" || session.loading} onClick={() => void session.login()}>Sign in</button>}
        </article>;
      })}
    </div>
    <section className="mt-12 max-w-3xl" aria-labelledby="agent-access">
      <h2 id="agent-access" className="text-2xl font-semibold text-gcc-navy">Agents use their own identity</h2>
      <p className="mt-3 text-slate-600">Machine clients use the OAuth 2.0 client-credentials flow and receive only their approved API scopes. Human login credentials are never shared with an agent.</p>
      <Link to="/architecture#identity" className="mt-4 inline-block font-semibold text-gcc-navy underline underline-offset-4">Read the authentication design and agent quickstart</Link>
    </section>
  </section>;
}

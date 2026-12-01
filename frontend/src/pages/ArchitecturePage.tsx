import { Link } from "react-router-dom";
import { useSession } from "../auth/AuthProvider";
import { ArchitectureFlow } from "../components/ArchitectureFlow";
import { usePageMeta } from "../hooks/usePageMeta";

const repository = "https://github.com/arshad98333/HAFIZAL-GHIDHA";
const decisions = [
  ["Python rules", "Model-generated shipment decisions", "Repeatable outcomes and testable rule precedence. Domain experts still need to maintain and approve the thresholds.", "cold_chain/domain/rules_engine.py"],
  ["Lexical retrieval", "A vector database", "A small bilingual corpus needs few dependencies. Explicit matching is easy to inspect, but vocabulary gaps reduce recall.", "cold_chain/domain/compliance_qa.py"],
  ["Managed Azure services", "An AKS cluster", "A static frontend and container API need little cluster administration. Cold starts and platform limits remain.", ".github/workflows/deploy-web.yml"],
  ["Auth0 and API scopes", "Custom password storage", "Standard login and machine-token flows share one verifier. Tenant setup and role administration add operational work.", "cold_chain/api/auth0.py"],
  ["FastAPI", "A separate JavaScript backend", "The API, CLI and tests share Python domain code. CPU-heavy jobs need separate workers.", "cold_chain/api/app.py"],
  ["Server-sent events", "WebSockets", "Each request needs progress and one answer. HTTP fits this flow; proxy timeouts still need handling.", "cold_chain/api/routes/compliance.py"],
  ["MongoDB traces", "A relational workflow", "Questions and rule context fit audit documents. Current writes are best effort; a pilot needs stronger delivery and retention guarantees.", "cold_chain/adapters/logbook.py"],
];

export function ArchitecturePage() {
  const session = useSession();
  usePageMeta("Engineering case study | HAFIZAL-GHIDHA", "Cold-chain architecture, design tradeoffs and measured AI evaluation results.");
  return <article className="mx-auto max-w-6xl px-4 py-12 sm:py-16" lang="en" dir="ltr">
    <header className="border-b border-slate-300 pb-9">
      <p className="text-sm font-medium text-gcc-teal">Engineering case study · Built by <a href="https://github.com/arshad98333" className="underline underline-offset-4">Arshad</a></p>
      <h1 className="mt-4 max-w-3xl text-4xl font-semibold leading-tight text-gcc-navy sm:text-5xl">Cold-chain decision support</h1>
      <p className="mt-5 max-w-3xl text-lg leading-relaxed text-slate-600">Quality teams need to know which rule applies to a shipment and what evidence is missing. This project combines repeatable assessments with AI explanations, traceable citations and exportable reports.</p>
      <p className="mt-4 text-sm text-slate-500">React / TypeScript · FastAPI / Python · Azure · MongoDB · Auth0 integration</p>
      <div className="mt-6 flex flex-wrap gap-3"><Link to="/simulation" className="btn-primary">Run a scenario</Link><a href={repository} className="btn-secondary">Read the source</a></div>
    </header>
    <section id="flow" className="py-10">
      <h2 className="text-2xl font-semibold text-gcc-navy">Request flow</h2>
      <p className="mt-3 max-w-3xl text-slate-600">Python rules calculate the assessment. The model explains retrieved references. A qualified officer decides what happens to a real shipment.</p>
      <figure className="mt-6">
        <div className="overflow-x-auto rounded-md border border-slate-300" tabIndex={0} role="region" aria-label="Scrollable system architecture diagram">
          <img src="/architecture.svg" alt="People and agents authenticate with Auth0; FastAPI checks permissions, applies rules and calls the advisory model. GitHub Actions deploys to Azure." className="min-w-[780px] w-full" width="1080" height="540" />
        </div>
        <figcaption className="mt-2 text-sm text-slate-500">Implemented Auth0 design; activation depends on tenant configuration. <a href="/architecture.svg" className="underline underline-offset-4">Open diagram</a></figcaption>
      </figure>
      <details className="mt-5 border-y border-slate-300 py-4">
        <summary className="cursor-pointer font-semibold text-gcc-navy">Explore the three request paths</summary>
        <ArchitectureFlow />
      </details>
    </section>
    <section id="decisions" className="pb-10">
      <h2 className="text-2xl font-semibold text-gcc-navy">Design tradeoffs</h2>
      <div className="mt-5 divide-y divide-slate-300 border-y border-slate-300">
        {decisions.map(([choice, alternative, reason, source]) => <details key={choice} className="py-4">
          <summary className="cursor-pointer font-semibold text-gcc-navy">{choice}<span className="ms-3 text-sm font-normal text-slate-500">Alternative: {alternative}</span></summary>
          <p className="mt-3 max-w-3xl leading-relaxed text-slate-600">{reason} <a className="text-gcc-teal underline underline-offset-4" href={`${repository}/blob/main/${source}`}>Source</a></p>
        </details>)}
      </div>
    </section>
    <section id="evidence" className="pb-10">
      <h2 className="text-2xl font-semibold text-gcc-navy">Measured results</h2>
      <p className="mt-3 text-sm text-slate-500">Public-data baseline: 30 November 2026. Small samples; see the protocol for scoring and source revisions.</p>
      <div className="mt-5 overflow-x-auto">
        <table className="w-full min-w-[540px] text-left text-sm">
          <caption className="sr-only">Recorded engineering and model evaluation evidence</caption>
          <thead><tr className="border-y border-slate-300"><th className="py-3 pe-5">Evaluation</th><th className="py-3 pe-5">Result</th><th className="py-3">Implication</th></tr></thead>
          <tbody className="divide-y divide-slate-200">
            <tr><th className="py-4 pe-5 font-medium">Rules regression</th><td className="py-4 pe-5">91 policy cases; 5,760 combinations</td><td className="py-4">Coverage of configured behavior; thresholds still need expert review.</td></tr>
            <tr><th className="py-4 pe-5 font-medium">Azure tool use / BFCL</th><td className="py-4 pe-5">19 / 20 simple calls; 12 / 20 irrelevant-call cases</td><td className="py-4">Unnecessary tool calls remain an improvement target.</td></tr>
            <tr><th className="py-4 pe-5 font-medium">Azure grounding / HotpotQA</th><td className="py-4 pe-5">10 / 24 exact answers; 3 / 24 grounded successes</td><td className="py-4">Answer accuracy exceeds evidence accuracy. Human review is essential.</td></tr>
          </tbody>
        </table>
      </div>
      <p className="mt-3 text-sm text-slate-600">K2 could not run because its hostname did not resolve. The report retains those unavailable cases.</p>
      <div className="mt-5 flex flex-wrap gap-5 text-sm font-semibold text-gcc-teal">
        <a href={`${repository}/tree/main/benchmarks/agentic/2026-11-30`} className="underline underline-offset-4">Raw results</a>
        <a href={`${repository}/blob/main/docs/AGENTIC_EVALUATION.md`} className="underline underline-offset-4">Reproduce the benchmark</a>
        <a href={`${repository}/actions`} className="underline underline-offset-4">CI checks</a>
      </div>
    </section>
    <section id="identity" className="border-t border-slate-300 py-8">
      <h2 className="text-2xl font-semibold text-gcc-navy">Access and agent integration</h2>
      <p className="mt-3 max-w-3xl text-slate-600">Auth0 uses PKCE for people and client credentials for agents. The API verifies tokens and endpoint scopes; secrets stay outside the browser.</p>
      <p className="mt-3 text-sm text-slate-500">{session.mode === "auth0" ? "Auth0 is configured on this deployment." : session.mode === "legacy" ? "This deployment uses legacy access tokens. Auth0 tenant activation is pending." : "Check the deployment authentication configuration before connecting an agent."}</p>
      <div className="mt-4 flex flex-wrap gap-5 text-sm font-semibold text-gcc-teal"><Link to="/workspaces" className="underline underline-offset-4">Team roles</Link><a href={`${repository}/blob/main/docs/AUTH0.md`} className="underline underline-offset-4">Agent setup and scopes</a></div>
    </section>
    <aside className="border-t border-slate-300 pt-7 text-sm leading-relaxed text-slate-600">
      <h2 className="font-semibold text-gcc-navy">Pilot readiness</h2>
      <p className="mt-2 max-w-3xl">This portfolio uses synthetic shipments. A customer pilot needs expert rule approval, stronger multilingual grounding, authenticated sensor ingestion and reliable audit delivery. <a href={`${repository}/blob/main/docs/architecture.md`} className="underline underline-offset-4">Engineering details</a></p>
    </aside>
  </article>;
}

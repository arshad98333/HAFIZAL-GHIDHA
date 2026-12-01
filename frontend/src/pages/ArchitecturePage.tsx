import { Link } from "react-router-dom";
import { ArchitectureFlow } from "../components/ArchitectureFlow";
import { usePageMeta } from "../hooks/usePageMeta";

const repository = "https://github.com/arshad98333/HAFIZAL-GHIDHA";
const decisions = [
  ["Rules decide; the model explains", "An LLM making shipment dispositions", "Identical inputs must produce the same disposition. A small, inspectable rules engine makes precedence and thresholds testable.", "Rules need expert maintenance. Determinism does not establish that a threshold is legally correct.", "cold_chain/domain/rules_engine.py"],
  ["Auth0 + API permissions", "Custom passwords or a shared browser API key", "Universal Login handles human identity; client credentials identify agents. Both meet an issuer- and audience-bound JWT verifier.", "Tenant setup, vendor availability and role administration remain operational dependencies.", "cold_chain/api/auth0.py"],
  ["Lexical rule retrieval", "A production vector database", "The reference corpus is small. Explicit Arabic normalization and domain terms keep matching inspectable and dependency-light.", "Paraphrases beyond the vocabulary can be missed. Embeddings were benchmarked separately, not quietly presented as a deployed RAG service.", "cold_chain/domain/compliance_qa.py"],
  ["FastAPI + one Python domain core", "A separate JavaScript backend", "Simulation, validation, evaluation and API routes share the same typed domain code. Tests exercise the logic used by the service.", "CPU-heavy work cannot occupy the request loop. Training stays outside the interactive API.", "cold_chain/api/app.py"],
  ["SSE over HTTP", "A WebSocket connection for every answer", "The interaction is a request followed by progress and an answer. SSE fits that direction and supports browser cancellation.", "Proxy timeouts still matter. The Azure adapter currently emits the completed answer as one delta, not token-by-token streaming.", "cold_chain/api/routes/compliance.py"],
  ["Container Apps + Static Web Apps", "An AKS cluster", "The API is a container and the UI is static. Managed services reduce the cluster operations required by this project.", "Cold starts and provider limits remain. Regional placement alone does not prove that every dependency meets a data-residency requirement.", ".github/workflows/deploy-web.yml"],
  ["MongoDB for advisory traces", "A relational transactional workflow", "Questions, retrieved context, step outputs and citation checks fit a document-shaped audit record.", "The audit write is best effort, not immutable or guaranteed. A regulated workflow needs stronger retention and delivery guarantees.", "cold_chain/adapters/logbook.py"],
];

export function ArchitecturePage() {
  usePageMeta("Engineering case study | HAFIZAL-GHIDHA", "Architecture, request flow, Auth0 agent access, design tradeoffs and reproducible AI evaluation evidence.");
  return <article className="mx-auto max-w-6xl px-4 py-12 sm:py-16" lang="en" dir="ltr">
    <header className="grid gap-8 border-b border-slate-300 pb-10 lg:grid-cols-[2fr_1fr]">
      <div>
        <p className="text-sm font-medium text-gcc-teal">Engineering case study / HAFIZAL-GHIDHA</p>
        <h1 className="mt-4 max-w-3xl text-4xl font-semibold leading-tight text-gcc-navy sm:text-5xl">AI advice with a deterministic foundation.</h1>
        <p className="mt-6 max-w-2xl text-lg leading-relaxed text-slate-600">A cold-chain decision-support project for GCC food teams. The engineering problem is to make the rules inspectable, the AI fallible, access explicit, and the evidence reproducible.</p>
        <div className="mt-7 flex flex-wrap gap-3"><Link to="/simulation" className="btn-primary">Run a scenario</Link><a href={repository} className="btn-secondary">Read the source</a></div>
      </div>
      <dl className="self-end space-y-5 text-sm">
        <div><dt className="text-slate-500">Built by</dt><dd className="mt-1 font-semibold text-gcc-navy"><a href="https://github.com/arshad98333" className="underline underline-offset-4">Arshad</a></dd></div>
        <div><dt className="text-slate-500">System</dt><dd className="mt-1">React / TypeScript · FastAPI / Python · Auth0 · Azure · MongoDB</dd></div>
        <div><dt className="text-slate-500">Scope</dt><dd className="mt-1">Portfolio application with synthetic scenarios and advisory AI; no claimed customer adoption or live fleet integration.</dd></div>
      </dl>
    </header>

    <nav aria-label="Case study sections" className="flex flex-wrap gap-x-6 gap-y-3 border-b border-slate-300 py-5 text-sm font-semibold text-gcc-navy">
      {[["flow", "Request flow"], ["decisions", "Tradeoffs"], ["identity", "Identity & agents"], ["evidence", "Evaluation evidence"], ["limits", "Next engineering steps"]].map(([id, label]) => <a key={id} href={`#${id}`} className="underline underline-offset-4">{label}</a>)}
    </nav>

    <section id="flow" className="scroll-mt-6 py-12">
      <h2 className="text-3xl font-semibold text-gcc-navy">Follow a request through the system</h2>
      <p className="mt-4 max-w-3xl text-slate-600">Simulation runs without an LLM. Human and agent advisory requests share the same permission boundary, rule corpus and provider interface. Select a path to inspect its components.</p>
      <figure className="mt-8">
        <div className="overflow-x-auto rounded-lg border border-slate-300" tabIndex={0} role="region" aria-label="Scrollable system architecture diagram">
          <img src="/architecture.svg" alt="People and agents authenticate with Auth0; FastAPI validates their tokens before accessing rules, advisory models and the audit logbook. GitHub Actions deploys the UI and API through Azure OIDC." className="min-w-[780px] w-full" width="1080" height="540" />
        </div>
        <figcaption className="mt-3 text-sm text-slate-500">Application topology and trust boundaries. <a href="/architecture.svg" className="underline underline-offset-4">Open the diagram</a>.</figcaption>
      </figure>
      <ArchitectureFlow />
      <div className="mt-8 grid gap-6 border-y border-slate-300 py-6 md:grid-cols-3">
        <div><h3 className="font-semibold text-gcc-navy">Browser boundary</h3><p className="mt-2 text-sm leading-relaxed text-slate-600">A static React bundle calls FastAPI over HTTPS. Production CORS lists the exact frontend origin. No model or machine-client secret is bundled.</p></div>
        <div><h3 className="font-semibold text-gcc-navy">Deployment boundary</h3><p className="mt-2 text-sm leading-relaxed text-slate-600">GitHub Actions validates main, signs into Azure with OIDC, builds a commit-tagged ACR image, checks the new API revision and readiness, then publishes the UI.</p></div>
        <div><h3 className="font-semibold text-gcc-navy">Decision boundary</h3><p className="mt-2 text-sm leading-relaxed text-slate-600">An explanation is not an approval. Qualified QA staff decide what happens to a real shipment; synthetic scenarios do not establish sensor provenance.</p></div>
      </div>
    </section>

    <section id="decisions" className="scroll-mt-6 pb-12">
      <h2 className="text-3xl font-semibold text-gcc-navy">Why these choices, and what they cost</h2>
      <p className="mt-4 max-w-3xl text-slate-600">These are decisions for this application's size and failure modes, not claims that one technology is universally better.</p>
      <div className="mt-8 divide-y divide-slate-300 border-y border-slate-300">
        {decisions.map(([choice, alternative, reason, cost, source]) => <section key={choice} className="grid gap-5 py-7 md:grid-cols-[1fr_2fr]">
          <div><h3 className="text-xl font-semibold text-gcc-navy">{choice}</h3><p className="mt-2 text-sm text-slate-500">Alternative considered: {alternative}</p><a className="mt-4 inline-block text-sm font-semibold text-gcc-teal underline underline-offset-4" href={`${repository}/blob/main/${source}`}>Inspect implementation</a></div>
          <div><p className="leading-relaxed text-slate-700">{reason}</p><p className="mt-3 text-sm leading-relaxed text-slate-600"><strong className="text-slate-800">Tradeoff:</strong> {cost}</p></div>
        </section>)}
      </div>
    </section>

    <section id="identity" className="scroll-mt-6 border-b border-slate-300 pb-12">
      <h2 className="text-3xl font-semibold text-gcc-navy">People sign in. Agents authenticate.</h2>
      <div className="mt-6 grid gap-8 md:grid-cols-2">
        <div><h3 className="text-xl font-semibold text-gcc-navy">Human access</h3><p className="mt-3 leading-relaxed text-slate-600">Auth0 Universal Login uses authorization code with PKCE. Administrators assign QA, transport, business or training permissions. A workspace link never assigns a role.</p><Link to="/workspaces" className="mt-4 inline-block font-semibold text-gcc-teal underline underline-offset-4">Explore workspaces</Link></div>
        <div><h3 className="text-xl font-semibold text-gcc-navy">Machine access</h3><p className="mt-3 leading-relaxed text-slate-600">A separately authorized machine client uses the client-credentials grant. RS256 validation fixes the issuer, API audience and signing algorithm. Endpoint scopes limit what an agent can call.</p><a href={`${repository}/blob/main/docs/AUTH0.md`} className="mt-4 inline-block font-semibold text-gcc-teal underline underline-offset-4">Agent setup and permission matrix</a></div>
      </div>
      <pre className="mt-7 overflow-x-auto rounded-md bg-gcc-navy p-5 text-sm leading-relaxed text-white"><code>{`# Credentials stay in the agent's environment\npython scripts/agent_client.py --env-file out/auth0-agent.env whoami\npython scripts/agent_client.py --env-file out/auth0-agent.env ask "Can partially thawed goods be refrozen?"`}</code></pre>
      <p className="mt-3 text-sm text-slate-500">Public simulation and this case study remain available without an account. Paid advisory endpoints require a valid token and the relevant permission.</p>
    </section>

    <section id="evidence" className="scroll-mt-6 py-12">
      <h2 className="text-3xl font-semibold text-gcc-navy">Evidence, including the uncomfortable results</h2>
      <p className="mt-4 max-w-3xl text-slate-600">Passing application tests and producing reliable model answers are different claims. The repository records both, with dataset checksums, source fingerprints and explicit failed or unavailable cases.</p>
      <div className="mt-7 overflow-x-auto">
        <table className="w-full min-w-[560px] border-collapse text-left text-sm">
          <caption className="sr-only">Recorded engineering and model evaluation evidence</caption>
          <thead><tr className="border-y border-slate-300"><th className="py-4 pe-5">Evidence</th><th className="py-4 pe-5">Recorded result</th><th className="py-4">Meaning and limits</th></tr></thead>
          <tbody className="divide-y divide-slate-200">
            <tr><th className="py-4 pe-5 font-medium">Application goldens</th><td className="py-4 pe-5">91 policy + 5 artifact cases; 5,760 scenario combinations</td><td className="py-4">Deterministic regression coverage, not proof of legal correctness.</td></tr>
            <tr><th className="py-4 pe-5 font-medium">Bilingual retrieval</th><td className="py-4 pe-5">6 / 6 release cases after the Arabic tokenizer repair</td><td className="py-4">A small targeted set; broader Arabic paraphrase coverage is still needed.</td></tr>
            <tr><th className="py-4 pe-5 font-medium">Public agent tasks</th><td className="py-4 pe-5">Azure: 19 / 20 simple tool calls; 12 / 20 irrelevant-call cases</td><td className="py-4">Pinned BFCL samples. Small sample sizes do not establish a leaderboard ranking.</td></tr>
            <tr><th className="py-4 pe-5 font-medium">Grounded reasoning</th><td className="py-4 pe-5">Azure agent: 10 / 24 exact answers; 3 / 24 grounded successes</td><td className="py-4">HotpotQA answer plus supporting-evidence accuracy is a clear improvement target.</td></tr>
            <tr><th className="py-4 pe-5 font-medium">Provider availability</th><td className="py-4 pe-5">K2 run blocked by hostname resolution</td><td className="py-4">Unavailable cases remain visible; they are not counted as successful evaluations.</td></tr>
          </tbody>
        </table>
      </div>
      <p className="mt-4 text-sm text-slate-500">Public model results were recorded on 30 November 2026; the bilingual release repair was verified on 1 December 2026. These are historical measurements, not live counters.</p>
      <div className="mt-5 flex flex-wrap gap-x-6 gap-y-3 text-sm font-semibold text-gcc-teal">
        <a href={`${repository}/tree/main/benchmarks/agentic/2026-11-30`} className="underline underline-offset-4">Raw benchmark records</a>
        <a href={`${repository}/blob/main/docs/AGENTIC_EVALUATION.md`} className="underline underline-offset-4">Dataset and scoring protocol</a>
        <a href={`${repository}/actions`} className="underline underline-offset-4">Current CI results</a>
      </div>
    </section>

    <section id="limits" className="scroll-mt-6 border-t border-slate-300 pt-10">
      <h2 className="text-3xl font-semibold text-gcc-navy">What I would tackle before a customer pilot</h2>
      <ul className="mt-6 max-w-4xl list-disc space-y-4 ps-5 leading-relaxed text-slate-700">
        <li><strong>Validate the rule corpus with domain experts.</strong> Track jurisdiction, source version and review ownership for every operational threshold.</li>
        <li><strong>Raise the grounded-answer bar.</strong> Expand multilingual held-out cases, test claim-level support and keep deterministic decisions outside the model.</li>
        <li><strong>Establish telemetry provenance.</strong> Add authenticated sensor ingestion, device identity and tamper checks before calling any scenario live.</li>
        <li><strong>Strengthen operations.</strong> Use shared rate limits across replicas, reliable audit delivery, defined retention and customer isolation before handling multiple businesses.</li>
      </ul>
      <p className="mt-8 text-sm text-slate-500">This project demonstrates an inspectable engineering approach. It does not claim certification, regulator endorsement, autonomous shipment approval or production customer scale.</p>
    </section>
  </article>;
}

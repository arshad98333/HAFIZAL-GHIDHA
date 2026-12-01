import { Link } from "react-router-dom";
import benchmark from "../../../benchmarks/agentic/2026-11-30/results.json";
import { useSession } from "../auth/AuthProvider";
import { ArchitectureFlow, TradeoffFlow } from "../components/ArchitectureFlow";
import { usePageMeta } from "../hooks/usePageMeta";

const repository = "https://github.com/arshad98333/HAFIZAL-GHIDHA";
const azure = benchmark.summaries.filter(result => result.provider === "azure");
const advisory = azure.find(result => result.track === "app_advisory")!;
function score(track: string, metric: string) {
  const result = azure.find(item => item.track === track)!;
  const value = (result.metrics as Record<string, number>)[metric];
  return `${Math.round(value * result.scheduled)} / ${result.scheduled}`;
}
const evidence = [
  ["Choose the right tool", score("bfcl_simple", "exact_call"), "Simple requests from a public tool-use test."],
  ["Avoid an unnecessary tool", score("bfcl_irrelevance", "exact_call"), "Eight cases still triggered an incorrect call."],
  ["Answer a two-source question", score("hotpot_agent", "answer_em"), "Correct answers on a public question set."],
  ["Answer with complete evidence", score("hotpot_agent", "grounded_success"), "Requires both a correct answer and its supporting evidence."],
  ["Cite only supplied rule numbers", score("app_advisory", "citation_membership"), "Checks reference numbers, not the truth of the advice."],
];
const lifecycle = [
  ["Information", "Six country profiles and 85 saved rule entries. Practice shipments cover four food groups, five fault types and four record formats."],
  ["Preparation", "Check dates, temperatures and missing readings. Recognise common English and Arabic terms. Practice data includes sensor faults and incomplete records."],
  ["Answers", "Fixed rules calculate the practice assessment. AI explains references for your question. A quality officer owns the real decision."],
  ["Access", "Use the website in English or Arabic, or connect an authorised automated assistant. Download a report for review."],
  ["Monitoring", "Check service availability, saved records, response time and failed answers. Ongoing customer performance has not been measured."],
  ["Ownership", "Arshad maintains the software. Before a pilot, a qualified food-safety reviewer must approve the rules and a customer owner must agree the operating procedures."],
];
const targets = [
  ["Review time", "20% less time", "Compare at least 50 paired reviews; check decision quality with an expert."],
  ["Availability", "99.5% per month", "Measure successful scheduled checks of the complete advice flow."],
  ["Response time", "95% within 10 seconds", "Measure complete answers under an agreed pilot workload."],
  ["Failed answers", "Below 1%", "Count timeouts, empty answers and interrupted responses as failures."],
  ["Review records", "100% accounted for", "Save each completed answer or report the storage failure."],
  ["Cost and waste", "Establish a baseline", "Record cost per completed answer and verified disposal weights before claiming savings."],
];

export function ArchitecturePage() {
  const session = useSession();
  usePageMeta("How it works | HAFIZAL-GHIDHA", "Follow a shipment from question to review. Explore design choices, measured AI results and proposed pilot targets.");
  return <article className="mx-auto max-w-6xl px-4 py-10 sm:py-14" lang="en" dir="ltr">
    <header className="border-b border-slate-300 pb-8">
      <p className="text-sm font-medium text-gcc-teal">Project guide · Built by <a href="https://github.com/arshad98333" className="underline underline-offset-4">Arshad</a></p>
      <h1 className="mt-3 text-4xl font-semibold leading-tight text-gcc-navy sm:text-5xl">From a shipment question to a decision</h1>
      <p className="mt-5 max-w-3xl text-lg leading-relaxed text-slate-700">Quality teams need to identify the rule, see the evidence and decide when to hold or escalate a shipment. Practise that review here, then explore the references behind an AI explanation.</p>
      <p className="mt-3 max-w-3xl text-sm text-slate-600">For warehouse officers, transport supervisors, food businesses and training teams. This portfolio uses sample shipments; customer outcomes have not been measured.</p>
      <div className="mt-5 flex flex-wrap gap-3"><Link to="/simulation" className="btn-primary">Try a shipment</Link><a href={repository} className="btn-secondary">Read the source</a></div>
    </header>
    <section id="flow" className="py-9" aria-labelledby="flow-heading">
      <h2 id="flow-heading" className="text-2xl font-semibold text-gcc-navy">1. Follow the work</h2>
      <ArchitectureFlow />
    </section>
    <section id="data" className="pb-9" aria-labelledby="data-heading">
      <h2 id="data-heading" className="text-2xl font-semibold text-gcc-navy">2. Know what goes in and who is responsible</h2>
      <dl className="mt-5 divide-y divide-slate-200 border-y border-slate-300">
        {lifecycle.map(([title, detail]) => <div key={title} className="grid gap-2 py-4 sm:grid-cols-[10rem_1fr]">
          <dt className="font-semibold text-gcc-navy">{title}</dt><dd className="max-w-3xl text-sm leading-relaxed text-slate-700">{detail}</dd>
        </div>)}
      </dl>
    </section>
    <section id="decisions" className="pb-9" aria-labelledby="decisions-heading">
      <h2 id="decisions-heading" className="text-2xl font-semibold text-gcc-navy">3. Understand the design choices</h2>
      <TradeoffFlow />
    </section>
    <section id="evidence" className="pb-9" aria-labelledby="evidence-heading">
      <h2 id="evidence-heading" className="text-2xl font-semibold text-gcc-navy">4. Read the measured results</h2>
      <p className="mt-3 max-w-3xl text-sm text-slate-600">Azure model test, 30 November 2026. These small samples measure tool use and evidence handling; they do not establish food-safety accuracy.</p>
      <div className="mt-5 divide-y divide-slate-200 border-y border-slate-300">
        {evidence.map(([label, value, meaning]) => <div key={label} className="grid gap-2 py-4 sm:grid-cols-[1fr_6rem_1.2fr]">
          <h3 className="text-sm font-medium text-gcc-navy">{label}</h3>
          <p className="font-semibold tabular-nums text-gcc-teal">{value}</p>
          <p className="text-sm text-slate-600">{meaning}</p>
        </div>)}
      </div>
      <p className="mt-4 max-w-3xl text-sm leading-relaxed text-slate-700">Response time: 95% of {advisory.scheduled} advice requests finished within {advisory.latency_p95_s!.toFixed(2)} seconds in this test. K2 could not run because its service address did not resolve. Rules checks cover 91 policy examples and 5,760 configured combinations.</p>
      <p className="mt-3 max-w-3xl text-sm text-slate-600">The clearest next improvement is evidence quality: only {score("hotpot_agent", "grounded_success")} answers met the full evidence check.</p>
      <div className="mt-4 flex flex-wrap gap-5 text-sm font-semibold text-gcc-teal">
        <a href={`${repository}/tree/main/benchmarks/agentic/2026-11-30`} className="underline underline-offset-4">Results and test data</a>
        <a href={`${repository}/blob/main/docs/AGENTIC_EVALUATION.md`} className="underline underline-offset-4">How we measured</a>
      </div>
    </section>
    <section id="impact" className="pb-9" aria-labelledby="impact-heading">
      <h2 id="impact-heading" className="text-2xl font-semibold text-gcc-navy">5. Define success for a pilot</h2>
      <p className="mt-3 max-w-3xl text-sm text-slate-600">Proposed pilot targets, not achieved outcomes. Agree these measures with a customer before testing real operations.</p>
      <dl className="mt-5 divide-y divide-slate-200 border-y border-slate-300">
        {targets.map(([name, target, method]) => <div key={name} className="grid gap-2 py-4 sm:grid-cols-[10rem_10rem_1fr]">
          <dt className="font-medium text-gcc-navy">{name}</dt><dd className="text-sm font-semibold text-gcc-teal">{target}</dd><dd className="text-sm text-slate-600">{method}</dd>
        </div>)}
      </dl>
    </section>
    <aside className="border-t border-slate-300 pt-7 text-sm leading-relaxed text-slate-600">
      <h2 className="text-lg font-semibold text-gcc-navy">Before real shipment use</h2>
      <p className="mt-2 max-w-3xl">Approve the rules, improve evidence quality, connect trusted shipment readings and make record storage reliable. {session.mode === "auth0" ? "This deployment has Auth0 sign-in configured." : session.mode === "legacy" ? "This deployment uses shared access tokens; individual Auth0 sign-in still needs activation." : "Sign-in configuration has not been confirmed."}</p>
      <div className="mt-4 flex flex-wrap gap-5 font-semibold text-gcc-teal">
        <Link to="/workspaces" className="underline underline-offset-4">Team access</Link>
        <a href={`${repository}/blob/main/docs/architecture.md`} className="underline underline-offset-4">Engineering details</a>
        <a href={`${repository}/blob/main/docs/operations.md#pilot-measures`} className="underline underline-offset-4">Measurement and operating plan</a>
      </div>
    </aside>
  </article>;
}

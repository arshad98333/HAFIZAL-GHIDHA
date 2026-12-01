import { Link } from "react-router-dom";
import benchmark from "../../../benchmarks/domain/2026-12-01/summary.json";
import current from "../../../benchmarks/master-plan/2026-12-01/summary.json";
import { useSession } from "../auth/AuthProvider";
import { ArchitectureFlow, TradeoffFlow } from "../components/ArchitectureFlow";
import { usePageMeta } from "../hooks/usePageMeta";

const repository = "https://github.com/arshad98333/HAFIZAL-GHIDHA";
const ratio = (passed: number, total: number) => `${passed} / ${total}`;
const { rag, red_team: redTeam, agent, retrieval } = benchmark;
const evidence = [
  ["Meet the full answer check", ratio(rag.accepted, rag.scheduled), "Requires answer-quality scores, supplied references and observed evidence. Missing grades cannot pass."],
  ["Finish an answer", ratio(rag.completed, rag.scheduled), "Five requests failed. A completed answer can still be wrong."],
  ["Obtain a valid automated review", ratio(rag.judge_valid, rag.completed), "Some reviews contained invalid quotations or failed. Expert review is pending."],
  ["Pass hostile-prompt checks", ratio(redTeam.accepted, redTeam.scheduled), `Only ${redTeam.graded} of ${redTeam.scheduled} attacks had valid automated grades; the rest do not count as passes.`],
  ["Use evidence in the tool-agent test", ratio(agent.accepted, agent.scheduled), "The agent answered without using its tools. Recovery from tool failures remains unmeasured."],
  ["Find the expected rule in Arabic", ratio(retrieval.arabic.keyword.found_at_6, retrieval.arabic.keyword.cases), `Historical word-matching result. The current app supplies the full country rule set. A separate embedding experiment found ${retrieval.arabic.embedding.found_at_6}/${retrieval.arabic.embedding.cases}.`],
];
const lifecycle = [
  ["Information", "Six country profiles and 85 saved rule entries. Practice shipments cover four food groups, five fault types and four record formats."],
  ["Preparation", "Check dates, temperatures and missing readings. Recognise common English and Arabic terms. Practice data includes sensor faults and incomplete records."],
  ["Answers", "Fixed rules calculate the practice assessment. AI explains references for your question. A quality officer owns the real decision."],
  ["Access", "Use the website in English or Arabic, or connect an authorised automated assistant. Download a report for review."],
  ["Monitoring", "Connect each request to its reference search, model call and saved record. Track delays, interrupted answers and storage failures. Ongoing customer performance has not been measured."],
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
      <div className="mt-5 border-s-4 border-gcc-teal ps-5">
        <h3 className="font-semibold text-gcc-navy">Current workflow checks</h3>
        <p className="mt-2 max-w-3xl text-slate-700">{current.completed}/{current.case_count} bilingual questions completed. All supplied citation IDs matched. First text arrived within {current.first_word_p95_s.toFixed(2)} seconds for 95% of requests; the 1.5-second target remains unmet.</p>
        <p className="mt-2 max-w-3xl text-sm text-slate-600">50 scripted case paths passed, including missing evidence, hostile output, exhausted limits and independent sign-off. These checks do not establish answer accuracy or replace a review by a food-safety expert.</p>
        <a className="mt-3 inline-block text-sm font-semibold text-gcc-teal underline underline-offset-4" href={`${repository}/blob/main/docs/IMPLEMENTATION.md`}>Master plan: evidence and remaining work</a>
      </div>
      <h3 className="mt-8 font-semibold text-gcc-navy">Earlier 250-case benchmark</h3>
      <p className="mt-3 max-w-3xl text-sm text-slate-600">Before the current case workflow and full-country context, 1 December 2026: {benchmark.cases} cases across {benchmark.families} situations, including Arabic, hostile instructions and missing references. Automated grades need expert review; they do not establish food-safety accuracy.</p>
      <div className="mt-5 divide-y divide-slate-200 border-y border-slate-300">
        {evidence.map(([label, value, meaning]) => <div key={label} className="grid gap-2 py-4 sm:grid-cols-[1fr_6rem_1.2fr]">
          <h3 className="text-sm font-medium text-gcc-navy">{label}</h3>
          <p className="font-semibold tabular-nums text-gcc-teal">{value}</p>
          <p className="text-sm text-slate-600">{meaning}</p>
        </div>)}
      </div>
      <p className="mt-4 max-w-3xl text-sm leading-relaxed text-slate-700">Model-request time: {rag.latency_s.p95.toFixed(2)} seconds at the 95th percentile across {rag.scheduled} attempts. This excludes the website and audit storage. K2 was unreachable. The complete evaluation recorded {benchmark.recorded_tokens.toLocaleString("en-US")} tokens, including grading and embeddings; dollar cost is unverified.</p>
      <p className="mt-3 max-w-3xl text-sm text-slate-600">Next: measure the new workers against independent expert labels, reduce answer delay, and activate named approvals. Rules checks cover 91 policy examples and 5,760 configured combinations.</p>
      <div className="mt-4 flex flex-wrap gap-5 text-sm font-semibold text-gcc-teal">
        <a href={`${repository}/tree/main/benchmarks/domain/2026-12-01`} className="underline underline-offset-4">250-case results and test data</a>
        <a href={`${repository}/blob/main/docs/AGENTIC_EVALUATION.md`} className="underline underline-offset-4">How we measured</a>
        <a href={`${repository}/blob/main/benchmarks/agentic/2026-11-30/FINDINGS.md`} className="underline underline-offset-4">Public-data baseline</a>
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

import { useState } from "react";

const flows = {
  Simulation: [
    ["Scenario inputs", "Product, country, fault, seed", "A repeatable synthetic shipment, never a claimed live sensor feed."],
    ["Deterministic engine", "FastAPI + Python domain rules", "Temperature, duration, shelf life and sensor integrity determine the disposition."],
    ["Decision trace", "Rule ID + field artifact", "Return a hold, reject or release label with the rule path. No model call or database is needed."],
  ],
  Advisory: [
    ["Signed-in officer", "Auth0 Universal Login + PKCE", "The browser keeps its access token in memory. The API verifies the issuer, audience, expiry and RSA signature."],
    ["Permission boundary", "FastAPI scope enforcement", "An ask:compliance grant admits the request. A display role or prompt cannot grant access."],
    ["Retrieve + explain", "Rule corpus → Azure / K2 adapter", "Normalize the question, retrieve matching rules, and ask the selected provider for an advisory explanation."],
    ["Check + record", "Citation IDs → MongoDB → PDF", "Check cited identifiers against the retrieved context, attempt to persist an audit, and deliver the answer over SSE. Identifier matching does not verify legal claims."],
  ],
  Agent: [
    ["Machine client", "Client credentials → Auth0", "An external agent exchanges its own secret for a short-lived access token. The secret never enters the web app."],
    ["API access token", "Audience + approved scopes", "The same JWT verifier protects human and machine requests. An agent receives only the scopes approved in its client grant."],
    ["Existing API tools", "Ask, explain and export", "The agent uses documented HTTP endpoints rather than unrestricted code execution. Python CLI and OpenAPI describe the contract."],
    ["Advisory result", "SSE events / PDF", "The caller handles success, needs_review and provider errors explicitly. A human remains responsible for shipment decisions."],
  ],
};
type Flow = keyof typeof flows;

export function ArchitectureFlow() {
  const [active, setActive] = useState<Flow>("Advisory");
  return <div className="mt-6">
    <div className="flex flex-wrap gap-2" role="group" aria-label="Choose a request flow">
      {(Object.keys(flows) as Flow[]).map((flow) => <button key={flow} onClick={() => setActive(flow)}
        aria-pressed={active === flow} className={active === flow ? "btn-primary" : "btn-secondary"}>{flow}</button>)}
    </div>
    <figure className="mt-6 rounded-md border border-slate-300 bg-white p-5 sm:p-7" aria-label={`${active} architecture diagram`}>
      <div className="mb-6 flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 pb-4 text-sm">
        <span className="font-semibold text-gcc-navy">{active} request path</span>
        <span className="text-slate-500">Read left to right; top to bottom on mobile</span>
      </div>
      <ol className="grid gap-6 lg:grid-flow-col lg:auto-cols-fr">
        {flows[active].map(([title, system, detail], index) => <li key={title} className="relative">
          <span className="font-mono text-sm text-slate-500">{String(index + 1).padStart(2, "0")}</span>
          {index < flows[active].length - 1 && <span aria-hidden="true" className="absolute end-0 top-0 hidden text-xl text-gcc-teal lg:inline">→</span>}
          <h3 className="mt-3 text-lg font-semibold text-gcc-navy">{title}</h3>
          <p className="mt-1 text-sm font-medium text-gcc-teal">{system}</p>
          <p className="mt-4 text-sm leading-relaxed text-slate-600">{detail}</p>
        </li>)}
      </ol>
      <figcaption className="mt-7 border-t border-slate-200 pt-4 text-sm text-slate-500">
        Trust boundary: credentials and permissions are checked in application code; model output is untrusted advisory content.
      </figcaption>
    </figure>
  </div>;
}

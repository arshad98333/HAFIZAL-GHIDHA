import { useEffect, useState } from "react";

const journeys = {
  "Practice a shipment": [
    ["Choose a shipment", "Pick the food, country and a problem such as a refrigeration failure."],
    ["Create the readings", "Create sample temperatures. The same settings and starting number give you the same shipment."],
    ["Check the facts", "Missing readings, broken sensors and invalid dates can prevent an assessment. Review the gaps before proceeding."],
    ["Apply the rules", "Compare temperature, time and expiry against fixed checks. See the rule behind the assessment."],
    ["Inspect the evidence", "Read the temperature chart and sample shipment record. This practice flow needs no AI call."],
    ["Decide what to do", "Use the result for training. A qualified officer must review the facts before acting on a real shipment."],
  ],
  "Ask for advice": [
    ["Enter a question", "Sign in, describe the concern and select the country and food category."],
    ["Prepare the question", "Check the selected food and country. The app recognises common English and Arabic terms and flags a food-category mismatch."],
    ["Load the country rules", "Supply every saved rule for the selected country, plus the shared Gulf rules. Experts must maintain these references as laws change."],
    ["Explain the evidence", "Read an AI explanation based on those references. The model cannot authorise the release of goods."],
    ["Check the references", "Review missing or unknown reference numbers. A recognised number alone does not prove the advice is correct."],
    ["Review and share", "Download a report for your quality team. The app also attempts to save a record; storage can fail."],
  ],
  "Review a case": [
    ["Record the evidence", "Enter readings or paste a record or transcript. Original images and audio uploads are not yet supported."],
    ["Confirm the facts", "A person confirms extracted values. Missing readings open a question; the app does not guess them."],
    ["Calculate the assessment", "Fixed rules set the assessment. AI workers cannot change it."],
    ["Prepare a draft", "Separate workers inspect rules, identify gaps, draft in English and Arabic, and check the claims. Calls and time are capped."],
    ["Review and sign", "A named officer reviews the draft. Holds, rejections, overrides and failed checks also require a different senior reviewer."],
    ["Keep the record", "Save stage changes and human reasons so review can resume later. Named approvals await activation of the selected Auth0 tenant."],
  ],
};

type Journey = keyof typeof journeys;

export function ArchitectureFlow() {
  const [journey, setJourney] = useState<Journey>("Practice a shipment");
  const [step, setStep] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [reducedMotion, setReducedMotion] = useState(() => window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  const steps = journeys[journey];
  const finished = step === steps.length - 1;

  useEffect(() => {
    const media = window.matchMedia("(prefers-reduced-motion: reduce)");
    const onChange = () => {
      setReducedMotion(media.matches);
      if (media.matches) setPlaying(false);
    };
    media.addEventListener("change", onChange);
    return () => media.removeEventListener("change", onChange);
  }, []);

  useEffect(() => {
    if (!playing) return;
    if (finished) {
      setPlaying(false);
      return;
    }
    const timer = window.setTimeout(() => setStep(step + 1), 2500);
    return () => window.clearTimeout(timer);
  }, [playing, step, finished]);

  function selectStep(index: number) {
    setPlaying(false);
    setStep(index);
  }

  return <figure className="mt-6" aria-label="From a shipment question to a human decision">
    <div className="flex flex-wrap gap-2" role="group" aria-label="Choose a walkthrough">
      {(Object.keys(journeys) as Journey[]).map(name => <button key={name}
        aria-pressed={journey === name} className={journey === name ? "btn-primary" : "btn-secondary"}
        onClick={() => { setJourney(name); selectStep(0); }}>{name}</button>)}
    </div>
    <ol className="journey-track" aria-label={`${journey} steps`}>
      {steps.map(([title], index) => <li key={title} className={index === step ? `current ${playing ? "playing" : ""}` : ""}>
        <button aria-current={index === step ? "step" : undefined} aria-controls="journey-explanation" onClick={() => selectStep(index)}>
          <span className="journey-number">Step {index + 1}</span>
          <span>{title}</span>
        </button>
        {index < steps.length - 1 && <span className="journey-arrow" aria-hidden="true">→</span>}
      </li>)}
    </ol>
    <div id="journey-explanation" className="min-h-32 border-y border-slate-300 py-5" aria-live="polite" aria-atomic="true">
      <p className="text-sm font-semibold text-gcc-teal">Step {step + 1} of {steps.length} · {steps[step][0]}</p>
      <p className="mt-2 max-w-3xl leading-relaxed text-slate-700">{steps[step][1]}</p>
    </div>
    <div className="mt-4 flex flex-wrap gap-2">
      {!reducedMotion && <button className="btn-primary" onClick={() => {
        if (finished) setStep(0);
        setPlaying(!playing);
      }}>{playing ? "Pause" : finished ? "Replay" : "Play walkthrough"}</button>}
      <button className="btn-secondary disabled:cursor-default disabled:opacity-50" disabled={finished} onClick={() => selectStep(step + 1)}>Next step</button>
      <button className="btn-secondary" onClick={() => selectStep(0)}>Start again</button>
    </div>
    <figcaption className="mt-3 text-sm text-slate-500">Illustrated walkthrough, not a live assessment. {reducedMotion ? "Motion is off. Choose any step to explore." : "Play it or choose any step."}</figcaption>
  </figure>;
}

const choices = [
  { name: "Shipment decisions", need: "Give the same assessment for the same facts",
    chosen: "Use fixed rules", benefit: "You can inspect and repeat each check.", cost: "Experts must maintain the thresholds.",
    other: "Let AI decide", drawback: "Answers can vary and may invent a rule." },
  { name: "Finding evidence", need: "Find a useful reference in a small rule collection",
    chosen: "Supply all country rules", benefit: "Different wording cannot hide a rule from this small collection.", cost: "Longer context uses more tokens and still needs claim verification.",
    other: "Search by meaning", drawback: "Useful for larger collections, but adds a retrieval step that can miss evidence." },
  { name: "Signing in", need: "Give people and automated assistants the right access",
    chosen: "Use a sign-in service", benefit: "Avoid maintaining a password system.", cost: "Account setup and access rules need an owner.",
    other: "Build password management", drawback: "Adds account recovery, security and ongoing support work." },
  { name: "Running the app", need: "Keep a small app available with limited maintenance",
    chosen: "Use managed hosting", benefit: "Azure runs the website and application.", cost: "Capacity limits, start-up delays and provider charges remain.",
    other: "Manage a server cluster", drawback: "Offers more control but needs more operating work." },
];

export function TradeoffFlow() {
  const [selected, setSelected] = useState(0);
  const choice = choices[selected];
  return <figure className="mt-5" aria-label="Design choices and their costs">
    <div role="group" aria-label="Choose a design decision" className="flex flex-wrap gap-2">
      {choices.map((item, index) => <button key={item.name} aria-pressed={index === selected}
        className={index === selected ? "btn-primary" : "btn-secondary"} onClick={() => setSelected(index)}>{item.name}</button>)}
    </div>
    <div className="mt-6" aria-live="polite" aria-atomic="true">
      <p className="border border-slate-300 bg-gcc-sand p-4 font-semibold text-gcc-navy">{choice.need}</p>
      <div className="choice-branches">
        <div className="choice-route">
          <p className="text-xs font-semibold uppercase tracking-wide text-gcc-teal">Selected approach</p>
          <h3 className="mt-2 font-semibold text-gcc-navy">{choice.chosen}</h3>
          <p className="mt-2 text-sm text-slate-700">{choice.benefit}</p>
          <p className="mt-3 text-sm text-slate-600"><strong>Cost:</strong> {choice.cost}</p>
        </div>
        <div className="choice-route">
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Alternative</p>
          <h3 className="mt-2 font-semibold text-gcc-navy">{choice.other}</h3>
          <p className="mt-2 text-sm text-slate-700">{choice.drawback}</p>
        </div>
      </div>
    </div>
  </figure>;
}

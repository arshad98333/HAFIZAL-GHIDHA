import { useState, type FormEvent } from "react";
import { cases, stageNames, type CaseRow, type ReviewCase } from "../api/cases";
import { useSession } from "../auth/AuthProvider";
import { CaseReview } from "../components/CaseReview";
import { usePageMeta } from "../hooks/usePageMeta";
import { useI18n } from "../i18n/context";
import { PRODUCTS, JURISDICTIONS } from "../lib/constants";
import { parseReadings } from "../lib/readings";

export function CasesPage() {
  const { lang, t } = useI18n();
  const ar = lang === "ar";
  const session = useSession();
  usePageMeta(ar ? "مراجعة الحالات | حافظ الغذاء" : "Case review | Hafizal Ghidha", "Evidence, assessment and named human review.");
  const [product, setProduct] = useState("chilled_dairy");
  const [country, setCountry] = useState("AE");
  const [readings, setReadings] = useState("");
  const [interval, setInterval] = useState("15");
  const [days, setDays] = useState("");
  const [source, setSource] = useState("");
  const [sourceKind, setSourceKind] = useState("structured");
  const [record, setRecord] = useState<ReviewCase | null>(null);
  const [rows, setRows] = useState<CaseRow[] | null>(null);
  const [advice, setAdvice] = useState<{ id: string; question: string }[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const run = async (work: () => Promise<void>) => {
    setBusy(true); setError("");
    try { await work(); } catch (err) { setError(err instanceof Error ? err.message : String(err)); }
    finally { setBusy(false); }
  };
  const create = (event: FormEvent) => {
    event.preventDefault();
    void run(async () => {
      const values = parseReadings(readings);
      if (values.some((v) => !Number.isFinite(v))) throw new Error(ar ? "أدخل درجات حرارة رقمية." : "Enter numeric temperatures.");
      setRecord(await cases.create({ product, jurisdiction: country, language: lang, readings_c: values, interval_min: interval ? Number(interval) : null, days_since_production: days ? Number(days) : null, source_kind: sourceKind, source_text: source }));
    });
  };
  return <div className="mx-auto max-w-6xl px-4 py-10">
    <div className="flex flex-wrap items-start justify-between gap-5">
      <div className="max-w-2xl"><h1 className="text-3xl font-semibold text-gcc-navy">{ar ? "مراجعة حالات الشحن" : "Shipment case review"}</h1><p className="mt-3 text-slate-600">{ar ? "اجمع الأدلة، راجع التقييم، ثم سجل القرار البشري. تبقى الحالة محفوظة أثناء انتظار المراجعة." : "Collect the evidence, review the assessment and record a human decision. Cases stay saved while review is pending."}</p></div>
      <div className="flex flex-wrap gap-2"><button className="btn-secondary" disabled={busy} onClick={() => void run(async () => setRows(await cases.list()))}>{ar ? "حالاتي المحفوظة" : "My saved cases"}</button>
        {session.identity?.permissions.includes("approve:cases") && <button className="btn-secondary" disabled={busy} onClick={() => void run(async () => { const result = await cases.queue(); setRows(result.cases); setAdvice(result.advice); })}>{ar ? "قائمة المراجعة" : "Review queue"}</button>}</div>
    </div>
    {rows !== null && <section className="mt-6"><h2 className="text-xl font-semibold">{ar ? "الحالات المحفوظة" : "Saved cases"}</h2>{rows.length === 0 && <p className="mt-3 text-slate-600">{ar ? "لا توجد حالات حالياً." : "No cases yet."}</p>}<ul className="mt-3 divide-y divide-slate-300">{rows.map((row) => <li key={row.id}><button className="flex w-full flex-wrap justify-between gap-3 py-4 text-start" onClick={() => void run(async () => setRecord(await cases.get(row.id)))}><span>{t(`products.${row.evidence.product}`)} / {t(`countries.${row.evidence.jurisdiction}`)}</span><span className="font-semibold text-gcc-teal">{stageNames[row.stage]?.[ar ? 1 : 0]}</span></button></li>)}</ul>
      {advice.length > 0 && <div className="mt-5"><h3 className="font-semibold">{ar ? "إجابات تحتاج مراجعة" : "Advice needing review"}</h3><ul className="mt-2 list-inside list-disc">{advice.map((item) => <li key={item.id}>{item.question}</li>)}</ul></div>}</section>}
    {!record ? <form onSubmit={create} className="card mt-8 max-w-3xl space-y-5">
      <h2 className="text-xl font-semibold text-gcc-navy">{ar ? "فتح حالة" : "Open a case"}</h2>
      <p className="text-sm text-slate-600">{ar ? "هذه تجربة استشارية. لا تدخل بيانات شخصية أو ملفات عملاء حقيقية قبل اعتماد سياسة الاحتفاظ." : "This is an advisory pilot. Use synthetic shipment data until a customer retention policy is agreed."}</p>
      <div className="grid gap-4 sm:grid-cols-2"><label>{t("simulation.product")}<select className="mt-1 w-full rounded border border-slate-300 p-2" value={product} onChange={(e) => setProduct(e.target.value)}>{PRODUCTS.map((p) => <option value={p} key={p}>{t(`products.${p}`)}</option>)}</select></label><label>{t("simulation.jurisdiction")}<select className="mt-1 w-full rounded border border-slate-300 p-2" value={country} onChange={(e) => setCountry(e.target.value)}>{JURISDICTIONS.map((c) => <option value={c} key={c}>{t(`countries.${c}`)}</option>)}</select></label></div>
      <label className="block">{ar ? "درجات الحرارة، مفصولة بفواصل" : "Temperatures, separated by commas"}<textarea value={readings} onChange={(e) => setReadings(e.target.value)} placeholder="3.2, 3.5, 4.1" className="mt-1 w-full rounded border border-slate-300 p-3" rows={2} /></label>
      <div className="grid gap-4 sm:grid-cols-2"><label>{ar ? "الفاصل بالدقائق" : "Interval in minutes"}<input value={interval} onChange={(e) => setInterval(e.target.value)} type="number" min={1} max={1440} className="mt-1 w-full rounded border border-slate-300 p-2" /></label><label>{ar ? "أيام منذ الإنتاج" : "Days since production"}<input value={days} onChange={(e) => setDays(e.target.value)} type="number" min={0} max={36500} className="mt-1 w-full rounded border border-slate-300 p-2" /></label></div>
      <details><summary className="cursor-pointer font-medium text-gcc-teal">{ar ? "إضافة نص مصدر للمراجعة" : "Add source text to review"}</summary><label className="mt-3 block">{ar ? "نوع المصدر" : "Source type"}<select value={sourceKind} onChange={(e) => setSourceKind(e.target.value)} className="mt-1 w-full rounded border border-slate-300 p-2"><option value="structured">{ar ? "قيم مدخلة يدوياً" : "Manually entered values"}</option>{["logger_csv", "chat_message", "qc_form_ocr", "voice_note"].map((k) => <option key={k} value={k}>{t(`simulation.artifacts.${k}`)}</option>)}</select></label><label className="mt-3 block">{ar ? "نص المصدر أو التفريغ النصي" : "Source text or transcript"}<textarea value={source} onChange={(e) => setSource(e.target.value)} maxLength={12000} rows={4} className="mt-1 w-full rounded border border-slate-300 p-3" /></label></details>
      <button className="btn-primary" disabled={busy}>{busy ? (ar ? "جارٍ فحص الأدلة…" : "Checking evidence…") : (ar ? "فتح الحالة وتقييمها" : "Open and assess case")}</button>
    </form> : <><button className="mt-6 font-semibold text-gcc-teal underline underline-offset-4" onClick={() => setRecord(null)}>{ar ? "فتح حالة أخرى" : "Open another case"}</button><CaseReview key={record.id} record={record} onChange={setRecord} /></>}
    {busy && <p role="status" className="mt-4">{ar ? "جارٍ المعالجة. قد يستغرق ذلك دقيقة." : "Processing. This can take up to a minute."}</p>}
    {error && <p role="alert" className="mt-4 text-red-800">{error}</p>}
  </div>;
}

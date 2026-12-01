import { useState } from "react";
import { downloadBlob, exportCasePdf } from "../api/client";
import { cases, stageNames, type ReviewCase } from "../api/cases";
import { useSession } from "../auth/AuthProvider";
import { useI18n } from "../i18n/context";
import { parseReadings } from "../lib/readings";
import { Markdown } from "./Markdown";

export function CaseReview({ record, onChange }: { record: ReviewCase; onChange: (record: ReviewCase) => void }) {
  const { lang, t } = useI18n();
  const session = useSession();
  const ar = lang === "ar";
  const [reason, setReason] = useState("");
  const [decision, setDecision] = useState("hold_for_qa");
  const [readings, setReadings] = useState(record.evidence.readings_c.join(", "));
  const [interval, setInterval] = useState(String(record.evidence.interval_min ?? ""));
  const [days, setDays] = useState(String(record.evidence.days_since_production ?? ""));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const canApprove = session.identity?.actor_type === "user" && session.identity.permissions.includes("approve:cases");
  const canSign = session.identity?.actor_type === "user" && session.identity.permissions.includes("signoff:cases");
  const name = (stage: string) => stageNames[stage]?.[ar ? 1 : 0] ?? stage;
  const act = async (action: string) => {
    setBusy(true); setError("");
    try {
      const body: Record<string, unknown> = { version: record.version, reason };
      if (["confirm-evidence", "answer"].includes(action)) {
        const values = parseReadings(readings);
        if (values.some((v) => !Number.isFinite(v))) throw new Error(ar ? "تحقق من القراءات الرقمية." : "Check the numeric readings.");
        body.evidence = { ...record.evidence, readings_c: values, interval_min: interval ? Number(interval) : null, days_since_production: days ? Number(days) : null };
      }
      if (action === "override") body.decision = decision;
      onChange(await cases.act(record.id, action, body));
      setReason("");
    } catch (err) { setError(err instanceof Error ? err.message : String(err)); }
    finally { setBusy(false); }
  };
  return <section className="mt-8 border-t border-slate-300 pt-8" aria-labelledby="case-heading">
    <div className="flex flex-wrap items-start justify-between gap-4">
      <div><p className="text-sm text-slate-600">{t(`countries.${record.evidence.jurisdiction}`)} / {t(`products.${record.evidence.product}`)}</p>
        <h2 id="case-heading" className="mt-1 text-2xl font-semibold text-gcc-navy">{name(record.stage)}</h2></div>
      <button className="btn-secondary" disabled={busy} onClick={async () => { try { onChange(await cases.get(record.id)); } catch { setError(ar ? "تعذر تحديث الحالة." : "Could not refresh the case."); } }}>{ar ? "تحديث" : "Refresh"}</button>
    </div>
    {record.assessment && <div className="assessment-summary"><p>{ar ? "التقييم المحسوب" : "Rule assessment"}: <strong>{t(`dispositions.${record.assessment.disposition}`)}</strong></p><span className="text-sm text-slate-600">{record.assessment.rule_id}</span></div>}
    <div className="mt-6 grid gap-8 lg:grid-cols-[minmax(0,1fr)_250px]">
      <div className="min-w-0 space-y-5">
        {record.escalation && <p role="status" className="rounded border border-amber-300 bg-amber-50 p-4 text-amber-950">{ar ? "لم تكتمل المراجعة الآلية. يلزم فحص الأدلة واعتماد مراجع أقدم." : record.escalation}</p>}
        {record.questions.length > 0 && <div><h3 className="font-semibold">{ar ? "الأدلة المطلوبة" : "Evidence needed"}</h3><ul className="mt-2 list-inside list-disc space-y-2">{record.questions.map((q) => <li key={q}>{q}</li>)}</ul></div>}
        {record.draft && <article className="card"><h3 className="mb-4 font-semibold text-gcc-navy">{ar ? "مسودة للمراجعة البشرية" : "Draft for human review"}</h3><Markdown text={record.draft[lang]} />
          <p className="mt-4 border-t border-slate-200 pt-3 text-sm text-slate-600">{ar ? "يجب على المراجع التحقق من الادعاءات والمصادر. لا تسمح هذه المسودة بالإفراج عن البضاعة." : "The reviewer must check the claims and sources. This draft does not authorize shipment release."}</p>
          {record.verification && !record.verification.supported && <p className="mt-3 font-semibold text-amber-900">{ar ? "لم يتم إثبات جميع الادعاءات." : "Some claims remain unverified."}</p>}
        </article>}
        {["confirm_evidence", "awaiting_evidence"].includes(record.stage) && <fieldset className="card space-y-3"><legend className="font-semibold">{ar ? "تأكيد القراءات" : "Confirm readings"}</legend>
          <label className="block">{ar ? "درجات الحرارة، مفصولة بفواصل" : "Temperatures, separated by commas"}<textarea className="mt-1 w-full rounded border border-slate-300 p-2" value={readings} onChange={(e) => setReadings(e.target.value)} /></label>
          <label className="block">{ar ? "الفاصل بالدقائق" : "Interval in minutes"}<input type="number" min={1} value={interval} onChange={(e) => setInterval(e.target.value)} className="ms-3 rounded border border-slate-300 px-2" /></label>
          <label className="block">{ar ? "أيام منذ الإنتاج" : "Days since production"}<input type="number" min={0} value={days} onChange={(e) => setDays(e.target.value)} className="ms-3 rounded border border-slate-300 px-2" /></label>
        </fieldset>}
        {!record.final && record.stage !== "returned" && <div className="space-y-3">
          <label className="block font-medium">{ar ? "سبب القرار أو ملاحظات المراجعة" : "Decision reason or review notes"}<textarea className="mt-1 w-full rounded border border-slate-300 p-3 font-normal" value={reason} maxLength={2000} onChange={(e) => setReason(e.target.value)} /></label>
          {["confirm_evidence", "awaiting_evidence"].includes(record.stage) && <button className="btn-primary" disabled={busy || !session.authenticated} onClick={() => void act(record.stage === "confirm_evidence" ? "confirm-evidence" : "answer")}>{ar ? "تأكيد ومتابعة" : "Confirm and continue"}</button>}
          {record.stage === "awaiting_approval" && canApprove && <div className="flex flex-wrap gap-3">
            <button className="btn-primary" disabled={busy} onClick={() => void act("approve")}>{ar ? "تسجيل الموافقة" : "Record approval"}</button>
            <button className="btn-secondary" disabled={busy || !reason.trim()} onClick={() => void act("return")}>{ar ? "إعادة مع الملاحظات" : "Return with comments"}</button>
            <details className="w-full"><summary className="cursor-pointer py-2 text-sm font-semibold">{ar ? "تجاوز التقييم مع ذكر السبب" : "Override assessment with a reason"}</summary><label className="block">{ar ? "القرار المقترح" : "Proposed decision"}<select className="ms-3 rounded border p-2" value={decision} onChange={(e) => setDecision(e.target.value)}>{["accept", "hold_for_qa", "reject", "insufficient_data"].map((v) => <option value={v} key={v}>{t(`dispositions.${v}`)}</option>)}</select></label><button className="btn-secondary mt-3" disabled={busy || !reason.trim()} onClick={() => void act("override")}>{ar ? "طلب اعتماد مراجع أقدم" : "Request senior sign-off"}</button></details>
          </div>}
          {record.stage === "awaiting_second_signoff" && canSign && <div className="flex flex-wrap gap-3"><button className="btn-primary" disabled={busy || !reason.trim()} onClick={() => void act("signoff")}>{ar ? "تسجيل الاعتماد الثاني" : "Record second sign-off"}</button><button className="btn-secondary" disabled={busy || !reason.trim()} onClick={() => void act("return")}>{ar ? "إعادة" : "Return"}</button></div>}
          {!canApprove && <p className="text-sm text-slate-600">{ar ? "الموافقة متاحة لحساب بشري مخول. الرموز المشتركة وحسابات الآلات لا يمكنها الموافقة." : "Approval requires an authorized human account. Shared tokens and machine accounts cannot approve."}</p>}
        </div>}
        {busy && <p role="status">{ar ? "جارٍ حفظ المراجعة…" : "Saving review…"}</p>}
        {error && <p role="alert" className="text-red-800">{error}</p>}
        {record.final && <div className="card"><h3 className="font-semibold">{ar ? "قرار بشري مسجل" : "Recorded human decision"}</h3><p>{t(`dispositions.${record.final.decision}`)}</p><p className="break-all text-sm text-slate-600">{record.final.actor}</p><button className="btn-secondary mt-4" disabled={busy} onClick={async () => {
          setBusy(true); setError("");
          try { downloadBlob(await exportCasePdf(record.id), `case-${record.id}.pdf`); }
          catch (err) { setError(err instanceof Error ? err.message : String(err)); }
          finally { setBusy(false); }
        }}>{ar ? "تنزيل سجل المراجعة (PDF بالإنجليزية)" : "Download review record (English PDF)"}</button></div>}
      </div>
      <aside><h3 className="font-semibold text-gcc-navy">{ar ? "سجل الحالة" : "Case history"}</h3><ol className="mt-3 divide-y divide-slate-200">{record.events.map((event, i) => <li className="py-3 text-sm" key={i}><p className="font-medium">{name(event.stage)}</p><time className="text-slate-600" dateTime={event.at}>{new Date(event.at).toLocaleString(ar ? "ar-AE" : "en-GB")}</time></li>)}</ol><p className="mt-4 text-sm text-slate-600">{ar ? "زمن المعالجة الآلية" : "Machine processing"}: {record.machine_seconds.toFixed(1)}s</p></aside>
    </div>
  </section>;
}

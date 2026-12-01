import { request } from "./client";

export type Evidence = {
  product: string; jurisdiction: string; language: "en" | "ar"; readings_c: number[];
  interval_min: number | null; days_since_production: number | null; ambient_c?: number | null;
  sensor_fault?: boolean; source_kind: string; source_text: string;
};
export type ReviewCase = {
  id: string; version: number; stage: string; checkpoint: string | null; due_at: string | null;
  evidence: Evidence; assessment: { disposition: string; rule_id: string } | null;
  questions: string[]; draft: { en: string; ar: string } | null;
  verification: { supported: boolean; issues: string[] } | null; escalation: string | null;
  events: { stage: string; at: string; reason: string }[];
  final: { decision: string; actor: string; at: string } | null;
  tokens: number; reserved_tokens: number; machine_seconds: number;
};
export type CaseRow = Pick<ReviewCase, "id" | "stage" | "evidence" | "assessment">;
export const cases = {
  list: () => request<CaseRow[]>("/cases"),
  queue: () => request<{ cases: CaseRow[]; advice: { id: string; question: string }[] }>("/review-queue"),
  get: (id: string) => request<ReviewCase>(`/cases/${encodeURIComponent(id)}`),
  create: (evidence: Evidence) => request<ReviewCase>("/cases", { method: "POST", body: JSON.stringify(evidence) }),
  act: (id: string, action: string, body: object) => request<ReviewCase>(`/cases/${encodeURIComponent(id)}/${action}`, { method: "POST", body: JSON.stringify(body) }),
};

export const stageNames: Record<string, [string, string]> = {
  created: ["Case opened", "فُتحت الحالة"], intake: ["Reading evidence", "قراءة الأدلة"],
  confirm_evidence: ["Confirm the evidence", "تأكيد الأدلة"], assessing: ["Checking the rules", "التحقق من القواعد"],
  researching: ["Checking sources and gaps", "فحص المصادر والنواقص"], awaiting_evidence: ["More evidence needed", "يلزم المزيد من الأدلة"],
  drafting: ["Preparing the advisory", "إعداد المشورة"], verifying: ["Checking the draft", "التحقق من المسودة"],
  awaiting_approval: ["Ready for human review", "جاهزة للمراجعة البشرية"],
  awaiting_second_signoff: ["Senior review required", "يلزم اعتماد المراجع الأقدم"],
  approved: ["Human review recorded", "سُجلت المراجعة البشرية"], returned: ["Returned with comments", "أُعيدت مع الملاحظات"],
};

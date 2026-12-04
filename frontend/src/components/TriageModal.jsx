import { useEffect, useState } from "react";
import { api } from "../api/client.js";
import Alert from "./Alert.jsx";
import PriorityBadge, { PRIORITY } from "./PriorityBadge.jsx";
import { btnPrimary, btnSecondary, inputCls, labelCls } from "./ui.js";

const empty = { heart_rate: "", bp_systolic: "", bp_diastolic: "", temperature: "", spo2: "", pain_level: "0" };

const METHOD_TEXT = {
  "ai+rules": "AI model + safety rules",
  rules: "Sirf safety rules (AI model maujood nahi)",
};

export default function TriageModal({ entry, onClose, onChanged }) {
  const [form, setForm] = useState(empty);
  const [symptomList, setSymptomList] = useState([]);
  const [symptoms, setSymptoms] = useState([]);
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const [result, setResult] = useState(null);
  const [overridePriority, setOverridePriority] = useState("");
  const [overrideReason, setOverrideReason] = useState("");
  const [overrideDone, setOverrideDone] = useState(null);

  useEffect(() => {
    api.triageSymptoms().then(setSymptomList).catch((e) => setError(e.message));
  }, []);

  useEffect(() => {
    const onKey = (e) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const set = (field) => (e) => setForm({ ...form, [field]: e.target.value });
  const toggle = (key) =>
    setSymptoms((s) => (s.includes(key) ? s.filter((k) => k !== key) : [...s, key]));

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setSaving(true);
    try {
      const res = await api.runTriage({
        appointment_id: entry.id,
        heart_rate: Number(form.heart_rate),
        bp_systolic: Number(form.bp_systolic),
        bp_diastolic: Number(form.bp_diastolic),
        temperature: Number(form.temperature),
        spo2: Number(form.spo2),
        pain_level: Number(form.pain_level),
        symptoms,
      });
      setResult(res);
      setOverridePriority(String(res.priority));
      onChanged?.();
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  }

  async function handleOverride() {
    setError("");
    setSaving(true);
    try {
      const res = await api.overrideTriage(entry.id, Number(overridePriority), overrideReason.trim());
      setOverrideDone(res);
      onChanged?.();
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  }

  const shown = overrideDone ? { priority: overrideDone.priority } : result;

  return (
    <div className="fixed inset-0 z-30 flex items-start justify-center overflow-y-auto bg-slate-900/50 p-4"
      onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div role="dialog" aria-modal="true" aria-labelledby="triage-title"
        className="my-6 w-full max-w-lg rounded-xl bg-white p-5 shadow-xl" data-testid="triage-modal">
        <div className="flex items-start justify-between gap-3">
          <div>
            <h2 id="triage-title" className="text-lg font-bold">Triage: Token #{entry.token_no}</h2>
            <p className="text-sm text-slate-500">
              {entry.patient_name}
              {entry.patient_age != null && ` · ${entry.patient_age} saal`}
            </p>
          </div>
          <button type="button" onClick={onClose} aria-label="Band karein"
            className="rounded-md border border-slate-300 px-2.5 py-1 text-sm text-slate-600 hover:bg-slate-50">
            Band
          </button>
        </div>

        {!result ? (
          <form onSubmit={handleSubmit} className="mt-4 space-y-4">
            {entry.triaged && (
              <Alert type="info">Is patient ki triage pehle ho chuki hai. Naya assessment purane ko badal dega.</Alert>
            )}
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label htmlFor="t-hr" className={labelCls}>Dil ki dhadkan (/min)</label>
                <input id="t-hr" type="number" required min={20} max={250} className={inputCls}
                  value={form.heart_rate} onChange={set("heart_rate")} />
              </div>
              <div>
                <label htmlFor="t-spo2" className={labelCls}>Oxygen SpO2 (%)</label>
                <input id="t-spo2" type="number" required min={50} max={100} className={inputCls}
                  value={form.spo2} onChange={set("spo2")} />
              </div>
              <div>
                <label htmlFor="t-sbp" className={labelCls}>BP upar wala</label>
                <input id="t-sbp" type="number" required min={40} max={300} className={inputCls}
                  value={form.bp_systolic} onChange={set("bp_systolic")} />
              </div>
              <div>
                <label htmlFor="t-dbp" className={labelCls}>BP neeche wala</label>
                <input id="t-dbp" type="number" required min={20} max={200} className={inputCls}
                  value={form.bp_diastolic} onChange={set("bp_diastolic")} />
              </div>
              <div>
                <label htmlFor="t-temp" className={labelCls}>Bukhar (C)</label>
                <input id="t-temp" type="number" step="0.1" required min={30} max={45} className={inputCls}
                  value={form.temperature} onChange={set("temperature")} />
              </div>
              <div>
                <label htmlFor="t-pain" className={labelCls}>Dard (0 se 10)</label>
                <input id="t-pain" type="number" required min={0} max={10} className={inputCls}
                  value={form.pain_level} onChange={set("pain_level")} />
              </div>
            </div>

            <fieldset>
              <legend className={labelCls}>Alamaat (jo hon un par tick karein)</legend>
              <div className="grid gap-1.5 sm:grid-cols-2">
                {symptomList.map((s) => (
                  <label key={s.key} className="flex cursor-pointer items-center gap-2 rounded-lg border border-slate-200 px-3 py-2 text-sm hover:bg-slate-50">
                    <input type="checkbox" checked={symptoms.includes(s.key)} onChange={() => toggle(s.key)} />
                    {s.label}
                  </label>
                ))}
              </div>
            </fieldset>

            <Alert type="error">{error}</Alert>
            <button type="submit" disabled={saving} className={`${btnPrimary} w-full`}>
              {saving ? "Hisab ho raha hai..." : "Triage karein"}
            </button>
            <p className="text-xs text-slate-500">
              AI sirf madadgar hai. Final faisla doctor/nurse ka hai, aur wo neeche se priority badal sakte hain.
            </p>
          </form>
        ) : (
          <div className="mt-4 space-y-4" data-testid="triage-result">
            <div className="rounded-xl bg-slate-50 p-4 text-center">
              <div className="text-xs font-semibold uppercase text-slate-500">
                {overrideDone ? "Staff ne priority badli" : "Priority"}
              </div>
              <div className="mt-2 text-2xl"><PriorityBadge priority={shown.priority} /></div>
              {!overrideDone && (
                <div className="mt-2 text-xs text-slate-500">{METHOD_TEXT[result.method] || result.method}</div>
              )}
            </div>

            {!overrideDone && (
              <>
                {result.model_label && result.rule_label && result.model_label !== result.rule_label && (
                  <Alert type="warning">
                    AI ka andaza <b>{result.model_label}</b> tha, lekin safety rule ne <b>{result.rule_label}</b> kaha, is liye zyada urgent wala chuna gaya.
                  </Alert>
                )}
                {result.reasons.length > 0 && (
                  <div data-testid="triage-reasons">
                    <div className="text-sm font-semibold">Safety rules ki wajoohat</div>
                    <ul className="mt-1 list-disc space-y-0.5 pl-5 text-sm text-slate-700">
                      {result.reasons.map((r) => <li key={r}>{r}</li>)}
                    </ul>
                  </div>
                )}
                {result.findings.length > 0 && (
                  <div data-testid="triage-findings">
                    <div className="text-sm font-semibold">Normal se bahar vitals</div>
                    <p className="mt-1 text-sm text-slate-700">{result.findings.join(" · ")}</p>
                  </div>
                )}
                {result.reasons.length === 0 && result.findings.length === 0 && (
                  <p className="text-sm text-slate-600">Vitals normal hain aur koi khatarnak alamat nahi mili.</p>
                )}
                {result.probabilities && (
                  <div>
                    <div className="text-sm font-semibold">AI ka imkaan</div>
                    <div className="mt-1 space-y-1">
                      {Object.entries(result.probabilities).map(([name, p]) => (
                        <div key={name} className="flex items-center gap-2 text-xs">
                          <span className="w-14 text-slate-600">{name}</span>
                          <div className="h-2 flex-1 overflow-hidden rounded-full bg-slate-200">
                            <div className="h-full rounded-full bg-violet-500" style={{ width: `${Math.round(p * 100)}%` }} />
                          </div>
                          <span className="w-9 text-right text-slate-600">{Math.round(p * 100)}%</span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                <div className="rounded-xl border border-slate-200 p-3">
                  <div className="text-sm font-semibold">Aap ko ye priority theek nahi lagti?</div>
                  <p className="text-xs text-slate-500">Doctor/nurse priority badal sakte hain. Wajah likhna zaroori hai, aur ye record hota hai.</p>
                  <div className="mt-2 grid gap-2 sm:grid-cols-3">
                    <select aria-label="Nayi priority" className={inputCls} value={overridePriority}
                      onChange={(e) => setOverridePriority(e.target.value)}>
                      {Object.entries(PRIORITY).map(([k, v]) => <option key={k} value={k}>{v.label}</option>)}
                    </select>
                    <input aria-label="Badalne ki wajah" className={`${inputCls} sm:col-span-2`} placeholder="Wajah (kam az kam 3 harf)"
                      value={overrideReason} onChange={(e) => setOverrideReason(e.target.value)} />
                  </div>
                  <button type="button" className={`${btnSecondary} mt-2 w-full`}
                    disabled={saving || overrideReason.trim().length < 3 || Number(overridePriority) === result.priority}
                    onClick={handleOverride}>
                    Priority badlein
                  </button>
                </div>
              </>
            )}

            {overrideDone && <Alert type="success">Priority badal di gayi aur queue update ho gayi.</Alert>}
            <Alert type="error">{error}</Alert>
            <button type="button" onClick={onClose} className={`${btnPrimary} w-full`}>Theek hai</button>
          </div>
        )}
      </div>
    </div>
  );
}

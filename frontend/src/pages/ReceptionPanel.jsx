import { useEffect, useState } from "react";
import { api } from "../api/client.js";
import { useAuth } from "../context/AuthContext.jsx";
import { usePolling } from "../hooks/usePolling.js";
import Alert from "../components/Alert.jsx";
import LiveBar from "../components/LiveBar.jsx";
import Stat from "../components/Stat.jsx";
import StatusBadge from "../components/StatusBadge.jsx";
import PriorityBadge from "../components/PriorityBadge.jsx";
import TriageModal from "../components/TriageModal.jsx";
import BedBoard from "../components/BedBoard.jsx";
import { btnDanger, btnPrimary, btnSecondary, cardCls, inputCls, labelCls } from "../components/ui.js";
import { waitLabel } from "../utils/format.js";

const emptyForm = { name: "", age: "", gender: "male", phone: "" };

export default function ReceptionPanel() {
  const { user } = useAuth();
  const [doctors, setDoctors] = useState([]);
  const [doctorId, setDoctorId] = useState("");
  const [form, setForm] = useState(emptyForm);
  const [formError, setFormError] = useState("");
  const [actionError, setActionError] = useState("");
  const [saving, setSaving] = useState(false);
  const [slip, setSlip] = useState(null);
  const [triageFor, setTriageFor] = useState(null);

  useEffect(() => {
    api.doctors(null, user.hospital_id).then((list) => {
      setDoctors(list);
      if (list.length) setDoctorId(String(list[0].id));
    }).catch((e) => setFormError(e.message));
  }, []);

  const queue = usePolling(
    () => (doctorId ? api.doctorQueueEntries(doctorId) : Promise.resolve(null)),
    5000,
    [doctorId]
  );

  const summary = usePolling(
    () => (doctorId ? api.doctorQueueSummary(doctorId) : Promise.resolve(null)),
    5000,
    [doctorId]
  );

  const suggestion = usePolling(() => api.suggestDoctor(), 8000);
  const best = (suggestion.data || []).find((r) => r.recommended);

  const set = (field) => (e) => setForm({ ...form, [field]: e.target.value });
  const doctor = doctors.find((d) => String(d.id) === doctorId);

  const entries = queue.data || [];
  const waiting = entries.filter((e) => e.status === "waiting");
  const serving = entries.find((e) => e.status === "in_consultation");
  const newWait = summary.data;   // estimate for a new arrival (AI or formula, from the server)
  const newWaitText = newWait
    ? `~${newWait.est_wait_for_new_minutes} min` +
      (newWait.est_low != null ? ` (${newWait.est_low}–${newWait.est_high})` : "")
    : "-";

  async function handleSubmit(e) {
    e.preventDefault();
    setFormError("");
    setSlip(null);
    setSaving(true);
    try {
      const appt = await api.walkIn({
        name: form.name.trim(),
        age: Number(form.age),
        gender: form.gender,
        phone: form.phone.trim(),
        doctor_id: Number(doctorId),
      });
      setSlip({ id: appt.id, age: Number(form.age), token_no: appt.token_no, patient: appt.patient_name, doctor: appt.doctor_name, wait: newWaitText });
      setForm(emptyForm);
      await queue.reload();
      await summary.reload();
    } catch (err) {
      setFormError(err.message);
    } finally {
      setSaving(false);
    }
  }

  async function act(label, fn) {
    if (!window.confirm(label)) return;
    setActionError("");
    try {
      await fn();
    } catch (err) {
      setActionError(err.message);
    } finally {
      await queue.reload();
    }
  }

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold">Reception Panel</h1>
        <p className="mt-1 text-sm text-slate-500">Issue tokens for walk-in patients and view the doctor's queue.</p>
      </div>

      <div className={cardCls}>
        <label htmlFor="doctor" className={labelCls}>Choose a doctor</label>
        <select id="doctor" className={inputCls} value={doctorId}
          onChange={(e) => { setDoctorId(e.target.value); setSlip(null); setFormError(""); }}>
          {doctors.map((d) => (
            <option key={d.id} value={d.id}>{d.name} ({d.department_name})</option>
          ))}
        </select>
        {best && String(best.doctor_id) !== doctorId && (
          <div className="mt-3" data-testid="suggestion">
            <Alert type="info">
              Shortest wait: <b>{best.name}</b> ({best.department}), about ~{best.est_wait_minutes} min, {best.waiting_count} patient(s).{" "}
              <button type="button" className="font-semibold underline" onClick={() => { setDoctorId(String(best.doctor_id)); setSlip(null); }}>
                Choose this doctor
              </button>
            </Alert>
          </div>
        )}
        {best && String(best.doctor_id) === doctorId && (
          <p className="mt-2 text-xs text-green-700" data-testid="suggestion-ok">This doctor currently has the shortest wait.</p>
        )}
      </div>

      <div className="grid gap-5 md:grid-cols-2">
        <div className={cardCls}>
          <h2 className="font-semibold">Walk-in patient</h2>
          <form onSubmit={handleSubmit} className="mt-4 space-y-3">
            <div>
              <label htmlFor="w-name" className={labelCls}>Patient name</label>
              <input id="w-name" required minLength={2} maxLength={100} className={inputCls}
                value={form.name} onChange={set("name")} />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label htmlFor="w-age" className={labelCls}>Age</label>
                <input id="w-age" type="number" required min={0} max={120} className={inputCls}
                  value={form.age} onChange={set("age")} />
              </div>
              <div>
                <label htmlFor="w-gender" className={labelCls}>Gender</label>
                <select id="w-gender" className={inputCls} value={form.gender} onChange={set("gender")}>
                  <option value="male">Male</option>
                  <option value="female">Female</option>
                  <option value="other">Other</option>
                </select>
              </div>
            </div>
            <div>
              <label htmlFor="w-phone" className={labelCls}>Phone</label>
              <input id="w-phone" type="tel" required minLength={7} maxLength={20} className={inputCls}
                value={form.phone} onChange={set("phone")} placeholder="03001234567" />
            </div>
            <Alert type="error">{formError}</Alert>
            <button type="submit" disabled={saving || !doctorId} className={`${btnPrimary} w-full`}>
              {saving ? "Issuing..." : "Issue token"}
            </button>
          </form>
        </div>

        <div className="space-y-5">
          {slip && (
            <div className={`${cardCls} border-teal-300 bg-teal-50 text-center`} data-testid="slip">
              <div className="text-sm font-medium text-teal-800">Token issued</div>
              <div className="my-2 text-6xl font-extrabold text-teal-700" data-testid="slip-token">#{slip.token_no}</div>
              <div className="font-semibold">{slip.patient}</div>
              <div className="text-sm text-slate-600">{slip.doctor}</div>
              <div className="mt-2 text-sm text-slate-600" data-testid="slip-wait">Estimated wait: {slip.wait}</div>
              <div className="mt-4 flex justify-center gap-2">
                <button type="button" className={btnPrimary} data-testid="slip-triage-btn"
                  onClick={() => setTriageFor({ id: slip.id, token_no: slip.token_no, patient_name: slip.patient,
                    patient_age: slip.age, priority: 3, triaged: false })}>
                  Start triage
                </button>
                <button type="button" className={btnSecondary} onClick={() => window.print()}>Print</button>
              </div>
            </div>
          )}
          <div className="grid grid-cols-2 gap-3">
            <Stat label="Waiting" value={waiting.length} tone="amber" />
            <Stat label="Wait for a new patient (min)" value={newWait ? newWait.est_wait_for_new_minutes : "-"} tone="sky" />
          </div>
        </div>
      </div>

      <div className={cardCls}>
        <div className="mb-3 flex items-center justify-between">
          <h2 className="font-semibold">Today's queue {doctor ? `· ${doctor.name}` : ""}</h2>
        </div>
        <LiveBar updatedAt={queue.updatedAt} onRefresh={queue.reload} />
        <div className="mt-3 space-y-3">
          <Alert type="error">{queue.error}</Alert>
          <Alert type="error">{actionError}</Alert>
        </div>

        {entries.length === 0 ? (
          <p className="mt-3 text-sm text-slate-500">No tokens today yet.</p>
        ) : (
          <div className="mt-3 overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="text-xs uppercase text-slate-500">
                <tr>
                  <th className="py-2 pr-3">Token</th>
                  <th className="py-2 pr-3">Patient</th>
                  <th className="py-2 pr-3">Source</th>
                  <th className="py-2 pr-3">Status</th>
                  <th className="py-2 pr-3">Priority</th>
                  <th className="py-2 pr-3">Wait</th>
                  <th className="py-2" />
                </tr>
              </thead>
              <tbody>
                {entries.map((q) => (
                  <tr key={q.id} className="border-t border-slate-100" data-testid="queue-row">
                    <td className="py-2 pr-3 font-bold text-teal-700">#{q.token_no}</td>
                    <td className="py-2 pr-3">{q.patient_name}</td>
                    <td className="py-2 pr-3">{q.source === "walkin" ? "Walk-in" : "Online"}</td>
                    <td className="py-2 pr-3"><StatusBadge status={q.status} /></td>
                    <td className="py-2 pr-3">
                      {q.status === "waiting" ? <PriorityBadge priority={q.priority} triaged={q.triaged} /> : "-"}
                    </td>
                    <td className="py-2 pr-3">{q.status === "waiting" ? waitLabel(q) : "-"}</td>
                    <td className="space-x-2 whitespace-nowrap py-2 text-right">
                      {q.status === "waiting" && (
                        <button type="button" className={btnSecondary} data-testid="triage-btn"
                          onClick={() => setTriageFor(q)}>
                          Triage
                        </button>
                      )}
                      {q.status === "waiting" && (
                        <button type="button" className={btnDanger}
                          onClick={() => act(`Cancel token #${q.token_no} (${q.patient_name})?`,
                            () => api.cancelAppointment(q.id))}>
                          Cancel
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <BedBoard />

      {triageFor && (
        <TriageModal entry={triageFor} onClose={() => setTriageFor(null)}
          onChanged={() => { queue.reload(); summary.reload(); }} />
      )}
    </div>
  );
}

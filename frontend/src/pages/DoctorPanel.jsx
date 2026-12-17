import { useEffect, useState } from "react";
import { api } from "../api/client.js";
import { usePolling } from "../hooks/usePolling.js";
import Alert from "../components/Alert.jsx";
import LiveBar from "../components/LiveBar.jsx";
import Spinner from "../components/Spinner.jsx";
import Stat from "../components/Stat.jsx";
import StatusBadge from "../components/StatusBadge.jsx";
import PriorityBadge from "../components/PriorityBadge.jsx";
import TriageModal from "../components/TriageModal.jsx";
import { btnDanger, btnPrimary, btnSecondary, cardCls, inputCls } from "../components/ui.js";
import { waitLabel } from "../utils/format.js";

export default function DoctorPanel() {
  const [profile, setProfile] = useState(null);
  const [profileError, setProfileError] = useState("");
  const [actionError, setActionError] = useState("");
  const [busy, setBusy] = useState(false);
  const [triageFor, setTriageFor] = useState(null);
  const queue = usePolling(() => api.myQueue(), 5000);

  useEffect(() => {
    api.myDoctorProfile().then(setProfile).catch((e) => setProfileError(e.message));
  }, []);

  async function run(action) {
    setBusy(true);
    setActionError("");
    try {
      await action();
    } catch (e) {
      setActionError(e.message);
    } finally {
      await queue.reload();
      setBusy(false);
    }
  }

  async function toggleAvailability() {
    setActionError("");
    try {
      setProfile(await api.setAvailability(profile.id, !profile.is_available));
    } catch (e) {
      setActionError(e.message);
    }
  }

  if (profileError) {
    return (
      <div className="mx-auto max-w-xl">
        <Alert type="warning">{profileError}</Alert>
      </div>
    );
  }

  const entries = queue.data || [];
  const serving = entries.find((e) => e.status === "in_consultation");
  const waiting = entries.filter((e) => e.status === "waiting");
  const finished = entries.filter((e) => e.status === "completed" || e.status === "no_show");
  const completedCount = entries.filter((e) => e.status === "completed").length;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">Doctor Panel</h1>
          {profile && (
            <p className="mt-1 text-sm text-slate-500">
              {profile.name} · {profile.department_name} · today's queue
            </p>
          )}
        </div>
        {profile && (
          <button type="button" onClick={toggleAvailability} className={profile.is_available ? btnSecondary : btnPrimary}>
            {profile.is_available ? "Go on leave (stop bookings)" : "Back to available"}
          </button>
        )}
      </div>

      {profile && !profile.is_available && (
        <Alert type="warning">You are currently "not available", so new tokens cannot be booked.</Alert>
      )}

      {profile && (
        <NoticeCard doctorId={profile.id} current={profile.notice}
          onChanged={() => api.myDoctorProfile().then(setProfile)} />
      )}

      <LiveBar updatedAt={queue.updatedAt} onRefresh={queue.reload} />
      <Alert type="error">{queue.error}</Alert>
      <Alert type="error">{actionError}</Alert>

      {queue.loading && !queue.data ? (
        <Spinner />
      ) : (
        <>
          <div className="grid grid-cols-3 gap-3">
            <Stat label="Waiting" value={waiting.length} tone="amber" />
            <Stat label="In consultation" value={serving ? `#${serving.token_no}` : "-"} tone="sky" />
            <Stat label="Completed" value={completedCount} tone="green" />
          </div>

          <div className={cardCls}>
            <h2 className="font-semibold">Currently in consultation</h2>
            {serving ? (
              <div className="mt-3 flex flex-wrap items-center justify-between gap-4" data-testid="serving-card">
                <div className="flex items-center gap-4">
                  <div className="flex h-16 w-16 items-center justify-center rounded-xl bg-sky-100 text-2xl font-extrabold text-sky-700">
                    {serving.token_no}
                  </div>
                  <div>
                    <div className="text-lg font-semibold">{serving.patient_name}</div>
                    <div className="text-sm capitalize text-slate-500">
                      {serving.patient_age} years · {serving.patient_gender}
                    </div>
                  </div>
                </div>
                <button type="button" disabled={busy} className={btnPrimary}
                  onClick={() => run(() => api.completeConsultation(serving.id))}>
                  Complete consultation
                </button>
              </div>
            ) : (
              <p className="mt-2 text-sm text-slate-500">No patient is inside right now.</p>
            )}

            <button type="button" className={`${btnPrimary} mt-5 w-full !py-3 !text-base`}
              disabled={busy || Boolean(serving) || waiting.length === 0}
              onClick={() => run(() => api.callNext())}>
              Call next patient
            </button>
            {serving && (
              <p className="mt-2 text-center text-xs text-slate-500">Complete the current patient's consultation first.</p>
            )}
            {!serving && waiting.length === 0 && (
              <p className="mt-2 text-center text-xs text-slate-500">No patient is waiting in the queue.</p>
            )}
          </div>

          <div className={cardCls}>
            <h2 className="font-semibold">Waiting list ({waiting.length})</h2>
            {waiting.length === 0 ? (
              <p className="mt-2 text-sm text-slate-500">No patients waiting.</p>
            ) : (
              <div className="mt-3 overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="text-xs uppercase text-slate-500">
                    <tr>
                      <th className="py-2 pr-3">#</th>
                      <th className="py-2 pr-3">Token</th>
                      <th className="py-2 pr-3">Patient</th>
                      <th className="py-2 pr-3">Age</th>
                      <th className="py-2 pr-3">Priority</th>
                      <th className="py-2 pr-3">Wait</th>
                      <th className="py-2" />
                    </tr>
                  </thead>
                  <tbody>
                    {waiting.map((w) => (
                      <tr key={w.id} className="border-t border-slate-100" data-testid="waiting-row">
                        <td className="py-2 pr-3 font-semibold">{w.position}</td>
                        <td className="py-2 pr-3 font-bold text-teal-700">#{w.token_no}</td>
                        <td className="py-2 pr-3">{w.patient_name}</td>
                        <td className="py-2 pr-3">{w.patient_age}</td>
                        <td className="py-2 pr-3"><PriorityBadge priority={w.priority} triaged={w.triaged} /></td>
                        <td className="py-2 pr-3" data-testid="doc-wait">{waitLabel(w)}</td>
                        <td className="space-x-2 whitespace-nowrap py-2 text-right">
                          <button type="button" className={btnSecondary} data-testid="triage-btn"
                            onClick={() => setTriageFor(w)}>
                            Triage
                          </button>
                          <button type="button" disabled={busy} className={btnDanger}
                            onClick={() => {
                              if (window.confirm(`Mark token #${w.token_no} (${w.patient_name}) as no-show?`))
                                run(() => api.markNoShow(w.id));
                            }}>
                            No-show
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          {finished.length > 0 && (
            <div className={cardCls}>
              <h2 className="font-semibold">Finished today ({finished.length})</h2>
              <ul className="mt-3 divide-y divide-slate-100 text-sm">
                {finished.map((f) => (
                  <li key={f.id} className="flex items-center justify-between py-2" data-testid="finished-row">
                    <span><span className="font-bold text-slate-700">#{f.token_no}</span> {f.patient_name}</span>
                    <StatusBadge status={f.status} />
                  </li>
                ))}
              </ul>
            </div>
          )}
        </>
      )}

      {triageFor && (
        <TriageModal entry={triageFor} onClose={() => setTriageFor(null)} onChanged={queue.reload} />
      )}
    </div>
  );
}


function NoticeCard({ doctorId, current, onChanged }) {
  const [kind, setKind] = useState("delay");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  async function send(e) {
    e.preventDefault();
    setError("");
    setNotice("");
    try {
      await api.postNotice(doctorId, kind, message.trim());
      setMessage("");
      setNotice("Notice sent to the patients in your queue and to the staff.");
      onChanged();
    } catch (err) {
      setError(err.message);
    }
  }

  async function clear() {
    setError("");
    setNotice("");
    try {
      await api.clearNotice(doctorId);
      setNotice("Notice cleared.");
      onChanged();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div className={cardCls} data-testid="notice-card">
      <h2 className="font-semibold">Notice to patients</h2>
      <p className="mt-1 text-xs text-slate-500">Tell patients about a delay or an emergency. They get a notification right away.</p>
      {current && <div className="mt-3"><Alert type="warning">Current notice: {current}</Alert></div>}
      <form onSubmit={send} className="mt-3 grid gap-2 sm:grid-cols-[auto_1fr_auto]">
        <select aria-label="Notice type" className={inputCls} value={kind} onChange={(e) => setKind(e.target.value)}>
          <option value="delay">Delay</option>
          <option value="emergency">Emergency</option>
          <option value="info">Information</option>
        </select>
        <input aria-label="Notice message" required minLength={3} maxLength={200} className={inputCls}
          placeholder="e.g. I am 30 minutes late today" value={message} onChange={(e) => setMessage(e.target.value)} />
        <button type="submit" className={btnPrimary}>Send notice</button>
      </form>
      {current && (
        <button type="button" onClick={clear} className="mt-3 text-sm font-semibold text-teal-700 underline">Clear notice</button>
      )}
      <div className="mt-3 space-y-2">
        <Alert type="error">{error}</Alert>
        <Alert type="success">{notice}</Alert>
      </div>
    </div>
  );
}

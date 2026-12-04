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
import { btnDanger, btnPrimary, btnSecondary, cardCls } from "../components/ui.js";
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
              {profile.name} · {profile.department_name} · aaj ki queue
            </p>
          )}
        </div>
        {profile && (
          <button type="button" onClick={toggleAvailability} className={profile.is_available ? btnSecondary : btnPrimary}>
            {profile.is_available ? "Chutti par jayein (booking band)" : "Wapas available karein"}
          </button>
        )}
      </div>

      {profile && !profile.is_available && (
        <Alert type="warning">Aap abhi "not available" hain, naye tokens book nahi ho rahe.</Alert>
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
            <Stat label="Abhi andar" value={serving ? `#${serving.token_no}` : "-"} tone="sky" />
            <Stat label="Complete" value={completedCount} tone="green" />
          </div>

          <div className={cardCls}>
            <h2 className="font-semibold">Abhi consultation me</h2>
            {serving ? (
              <div className="mt-3 flex flex-wrap items-center justify-between gap-4" data-testid="serving-card">
                <div className="flex items-center gap-4">
                  <div className="flex h-16 w-16 items-center justify-center rounded-xl bg-sky-100 text-2xl font-extrabold text-sky-700">
                    {serving.token_no}
                  </div>
                  <div>
                    <div className="text-lg font-semibold">{serving.patient_name}</div>
                    <div className="text-sm capitalize text-slate-500">
                      {serving.patient_age} saal · {serving.patient_gender}
                    </div>
                  </div>
                </div>
                <button type="button" disabled={busy} className={btnPrimary}
                  onClick={() => run(() => api.completeConsultation(serving.id))}>
                  Consultation complete karein
                </button>
              </div>
            ) : (
              <p className="mt-2 text-sm text-slate-500">Abhi koi patient andar nahi hai.</p>
            )}

            <button type="button" className={`${btnPrimary} mt-5 w-full !py-3 !text-base`}
              disabled={busy || Boolean(serving) || waiting.length === 0}
              onClick={() => run(() => api.callNext())}>
              Agla patient bulayein (Next)
            </button>
            {serving && (
              <p className="mt-2 text-center text-xs text-slate-500">Pehle maujooda patient ki consultation complete karein.</p>
            )}
            {!serving && waiting.length === 0 && (
              <p className="mt-2 text-center text-xs text-slate-500">Queue me koi patient intezar me nahi hai.</p>
            )}
          </div>

          <div className={cardCls}>
            <h2 className="font-semibold">Waiting list ({waiting.length})</h2>
            {waiting.length === 0 ? (
              <p className="mt-2 text-sm text-slate-500">Koi patient waiting me nahi.</p>
            ) : (
              <div className="mt-3 overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="text-xs uppercase text-slate-500">
                    <tr>
                      <th className="py-2 pr-3">#</th>
                      <th className="py-2 pr-3">Token</th>
                      <th className="py-2 pr-3">Patient</th>
                      <th className="py-2 pr-3">Umar</th>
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
                              if (window.confirm(`Token #${w.token_no} (${w.patient_name}) ko no-show mark karna hai?`))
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
              <h2 className="font-semibold">Aaj ke mukammal ({finished.length})</h2>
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

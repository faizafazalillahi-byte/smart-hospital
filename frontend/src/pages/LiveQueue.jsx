import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client.js";
import { usePolling } from "../hooks/usePolling.js";
import Alert from "../components/Alert.jsx";
import LiveBar from "../components/LiveBar.jsx";
import Spinner from "../components/Spinner.jsx";
import StatusBadge from "../components/StatusBadge.jsx";
import { btnPrimary, btnSecondary, cardCls, inputCls } from "../components/ui.js";

function TokenCard({ s }) {
  const waiting = s.status === "waiting";

  return (
    <div className={cardCls} data-testid="live-card">
      <div className="flex items-start justify-between gap-3">
        <div>
          <div className="text-sm text-slate-500">Your token</div>
          <div className="text-5xl font-extrabold text-teal-700" data-testid="live-token">#{s.token_no}</div>
        </div>
        <div className="text-right">
          <div className="font-semibold">{s.doctor_name}</div>
          <div className="mt-1.5"><StatusBadge status={s.status} /></div>
        </div>
      </div>

      {s.doctor_notice && (
        <div className="mb-4">
          <div data-testid="doctor-notice"><Alert type="warning">Notice from the doctor: {s.doctor_notice}</Alert></div>
        </div>
      )}
      {waiting && (
        <>
          {s.position === 1 && (
            <div className="mt-4">
              <Alert type="success">You are next! Please be ready near the doctor's room.</Alert>
            </div>
          )}
          {s.position === 2 && (
            <div className="mt-4">
              <div data-testid="turn-approaching"><Alert type="info">Your turn is approaching. 1 patient is ahead of you.</Alert></div>
            </div>
          )}
          <div className="mt-5 grid grid-cols-3 gap-3 text-center">
            <div className="rounded-xl bg-teal-50 p-3">
              <div className="text-3xl font-extrabold text-teal-700" data-testid="live-position">{s.position}</div>
              <div className="text-xs font-semibold uppercase text-teal-700/80">Your position</div>
            </div>
            <div className="rounded-xl bg-amber-50 p-3">
              <div className="text-3xl font-extrabold text-amber-700" data-testid="live-ahead">{s.patients_ahead}</div>
              <div className="text-xs font-semibold uppercase text-amber-700/80">Ahead of you</div>
            </div>
            <div className="rounded-xl bg-sky-50 p-3">
              <div className="text-3xl font-extrabold text-sky-700" data-testid="live-wait">~{s.est_wait_minutes}</div>
              <div className="text-xs font-semibold uppercase text-sky-700/80">Minutes wait</div>
            </div>
          </div>
          {s.est_method === "ai" && s.est_high != null ? (
            <p className="mt-3 text-xs text-slate-500" data-testid="live-range">
              <span className="mr-1.5 rounded-full bg-violet-100 px-2 py-0.5 font-semibold text-violet-700">AI estimate</span>
              Usually <b>{s.est_low} to {s.est_high} minutes</b> (80% likely). This updates automatically as the queue changes.
            </p>
          ) : (
            <p className="mt-3 text-xs text-slate-500" data-testid="live-range">
              Estimate: patients ahead of you x the doctor's average time.
            </p>
          )}
          <p className="mt-3 text-xs text-slate-500">
            Note: more urgent (emergency) patients may be seen first, so your position can change.
          </p>
          <p className="mt-3 text-sm text-slate-600">
            Now serving:{" "}
            <span className="font-semibold">
              {s.now_serving_token ? `Token #${s.now_serving_token}` : "nobody is inside right now"}
            </span>
          </p>
        </>
      )}

      {waiting && <LateReporter appointmentId={s.appointment_id} />}

      {s.status === "in_consultation" && (
        <div className="mt-4">
          <Alert type="info">It's your turn. Please go in to see the doctor.</Alert>
        </div>
      )}
      {s.status === "completed" && (
        <div className="mt-4">
          <Alert type="success">Your consultation is complete. Thank you!</Alert>
        </div>
      )}
      {s.status === "no_show" && (
        <div className="mt-4">
          <Alert type="warning">You were not present when your turn came, so your token was closed.</Alert>
        </div>
      )}
    </div>
  );
}

export default function LiveQueue() {
  const { data, error, loading, updatedAt, reload } = usePolling(() => api.myQueueStatus(), 5000);

  return (
    <div className="mx-auto max-w-xl space-y-4">
      <div>
        <h1 className="text-2xl font-bold">Live Queue</h1>
        <p className="mt-1 text-sm text-slate-500">Live position of today's tokens. This page updates by itself.</p>
      </div>

      <LiveBar updatedAt={updatedAt} onRefresh={reload} />
      <Alert type="error">{error}</Alert>

      {loading && !data ? (
        <Spinner />
      ) : data && data.length === 0 ? (
        <div className={`${cardCls} text-center`}>
          <p className="text-slate-600">You have no token for today.</p>
          <Link to="/doctors" className={`${btnPrimary} mt-4`}>Book a token</Link>
        </div>
      ) : (
        data?.map((s) => <TokenCard key={s.appointment_id} s={s} />)
      )}
    </div>
  );
}


function LateReporter({ appointmentId }) {
  const [minutes, setMinutes] = useState("10");
  const [sent, setSent] = useState(null);
  const [error, setError] = useState("");

  async function send() {
    setError("");
    setSent(null);
    try {
      await api.reportLate(appointmentId, Number(minutes));
      setSent(Number(minutes));
    } catch (e) {
      setError(e.message);
    }
  }

  return (
    <div className="mt-4 rounded-xl border border-slate-200 bg-white p-3" data-testid="late-reporter">
      <div className="text-sm font-semibold">Running late?</div>
      <div className="mt-2 flex flex-wrap gap-2">
        <select aria-label="Minutes late" className={`${inputCls} !w-auto`} value={minutes} onChange={(e) => setMinutes(e.target.value)}>
          <option value="5">5 minutes</option>
          <option value="10">10 minutes</option>
          <option value="15">15 minutes</option>
          <option value="30">30 minutes</option>
        </select>
        <button type="button" onClick={send} className={btnSecondary}>Tell the clinic</button>
      </div>
      {sent && <p className="mt-2 text-sm text-green-700">The clinic knows you will be about {sent} minutes late.</p>}
      <div className="mt-2"><Alert type="error">{error}</Alert></div>
    </div>
  );
}

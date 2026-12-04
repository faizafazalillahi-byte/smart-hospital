import { Link } from "react-router-dom";
import { api } from "../api/client.js";
import { usePolling } from "../hooks/usePolling.js";
import Alert from "../components/Alert.jsx";
import LiveBar from "../components/LiveBar.jsx";
import Spinner from "../components/Spinner.jsx";
import StatusBadge from "../components/StatusBadge.jsx";
import { btnPrimary, cardCls } from "../components/ui.js";

function TokenCard({ s }) {
  const waiting = s.status === "waiting";

  return (
    <div className={cardCls} data-testid="live-card">
      <div className="flex items-start justify-between gap-3">
        <div>
          <div className="text-sm text-slate-500">Aap ka token</div>
          <div className="text-5xl font-extrabold text-teal-700" data-testid="live-token">#{s.token_no}</div>
        </div>
        <div className="text-right">
          <div className="font-semibold">{s.doctor_name}</div>
          <div className="mt-1.5"><StatusBadge status={s.status} /></div>
        </div>
      </div>

      {waiting && (
        <>
          {s.position === 1 && (
            <div className="mt-4">
              <Alert type="success">Aap agle hain! Doctor ke kamre ke paas tayyar rahein.</Alert>
            </div>
          )}
          <div className="mt-5 grid grid-cols-3 gap-3 text-center">
            <div className="rounded-xl bg-teal-50 p-3">
              <div className="text-3xl font-extrabold text-teal-700" data-testid="live-position">{s.position}</div>
              <div className="text-xs font-semibold uppercase text-teal-700/80">Aap ka number</div>
            </div>
            <div className="rounded-xl bg-amber-50 p-3">
              <div className="text-3xl font-extrabold text-amber-700" data-testid="live-ahead">{s.patients_ahead}</div>
              <div className="text-xs font-semibold uppercase text-amber-700/80">Aap se pehle</div>
            </div>
            <div className="rounded-xl bg-sky-50 p-3">
              <div className="text-3xl font-extrabold text-sky-700" data-testid="live-wait">~{s.est_wait_minutes}</div>
              <div className="text-xs font-semibold uppercase text-sky-700/80">Minute wait</div>
            </div>
          </div>
          {s.est_method === "ai" && s.est_high != null ? (
            <p className="mt-3 text-xs text-slate-500" data-testid="live-range">
              <span className="mr-1.5 rounded-full bg-violet-100 px-2 py-0.5 font-semibold text-violet-700">AI andaza</span>
              Aam tor par <b>{s.est_low} se {s.est_high} minute</b> (80% imkaan). Queue badalne par ye khud badalta hai.
            </p>
          ) : (
            <p className="mt-3 text-xs text-slate-500" data-testid="live-range">
              Andaza: aap se pehle ke patients x doctor ka average waqt.
            </p>
          )}
          <p className="mt-3 text-xs text-slate-500">
            Dhyan: zyada urgent (emergency) mareez aage aa sakte hain, is liye aap ka number badal sakta hai.
          </p>
          <p className="mt-3 text-sm text-slate-600">
            Abhi chal raha hai:{" "}
            <span className="font-semibold">
              {s.now_serving_token ? `Token #${s.now_serving_token}` : "abhi koi patient andar nahi"}
            </span>
          </p>
        </>
      )}

      {s.status === "in_consultation" && (
        <div className="mt-4">
          <Alert type="info">Aap ki baari hai. Doctor se milne ke liye andar jayein.</Alert>
        </div>
      )}
      {s.status === "completed" && (
        <div className="mt-4">
          <Alert type="success">Aap ki consultation mukammal ho gayi. Shukriya!</Alert>
        </div>
      )}
      {s.status === "no_show" && (
        <div className="mt-4">
          <Alert type="warning">Aap ki baari par aap maujood nahi the, is liye token band kar diya gaya.</Alert>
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
        <p className="mt-1 text-sm text-slate-500">Aaj ke tokens ki live position. Page khud update hota rehta hai.</p>
      </div>

      <LiveBar updatedAt={updatedAt} onRefresh={reload} />
      <Alert type="error">{error}</Alert>

      {loading && !data ? (
        <Spinner />
      ) : data && data.length === 0 ? (
        <div className={`${cardCls} text-center`}>
          <p className="text-slate-600">Aaj ka aap ka koi token nahi hai.</p>
          <Link to="/doctors" className={`${btnPrimary} mt-4`}>Token book karein</Link>
        </div>
      ) : (
        data?.map((s) => <TokenCard key={s.appointment_id} s={s} />)
      )}
    </div>
  );
}

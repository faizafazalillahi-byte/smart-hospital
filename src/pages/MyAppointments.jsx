import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client.js";
import Alert from "../components/Alert.jsx";
import Spinner from "../components/Spinner.jsx";
import StatusBadge from "../components/StatusBadge.jsx";
import { btnDanger, btnPrimary, btnSecondary, cardCls } from "../components/ui.js";
import { formatDate, relativeDay } from "../utils/format.js";

export default function MyAppointments() {
  const [items, setItems] = useState(null);
  const [error, setError] = useState("");
  const [busyId, setBusyId] = useState(null);

  const load = useCallback(() => {
    setError("");
    return api.myAppointments().then(setItems).catch((e) => setError(e.message));
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  async function handleCancel(appt) {
    if (!window.confirm(`Token #${appt.token_no} (${appt.doctor_name}) cancel karna hai?`)) return;
    setBusyId(appt.id);
    try {
      await api.cancelAppointment(appt.id);
      await load();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusyId(null);
    }
  }

  return (
    <div>
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Mere Tokens</h1>
        <div className="flex gap-2">
          <button type="button" onClick={load} className={btnSecondary}>Refresh</button>
          <Link to="/doctors" className={btnPrimary}>Naya token</Link>
        </div>
      </div>

      <div className="mt-5 space-y-3">
        <Alert type="error">{error}</Alert>

        {items === null && !error ? (
          <Spinner />
        ) : items && items.length === 0 ? (
          <div className={`${cardCls} text-center text-slate-500`}>
            Abhi koi token nahi hai. <Link to="/doctors" className="font-semibold text-teal-700 hover:underline">Doctor chunein</Link>
          </div>
        ) : (
          items?.map((a) => (
            <div key={a.id} className={`${cardCls} flex items-center gap-4`} data-testid="appointment-card">
              <div className="flex h-16 w-16 shrink-0 flex-col items-center justify-center rounded-xl bg-teal-50 text-teal-700">
                <span className="text-[10px] font-semibold uppercase">Token</span>
                <span className="text-2xl font-extrabold leading-none">{a.token_no}</span>
              </div>
              <div className="min-w-0 flex-1">
                <div className="truncate font-semibold">{a.doctor_name}</div>
                <div className="text-sm text-slate-500">
                  {formatDate(a.appointment_date)}
                  {relativeDay(a.appointment_date) && ` · ${relativeDay(a.appointment_date)}`}
                  {" · "}{a.source === "walkin" ? "Walk-in" : "Online"}
                </div>
                <div className="mt-1.5"><StatusBadge status={a.status} /></div>
              </div>
              {a.status === "waiting" && (
                <button type="button" className={btnDanger} disabled={busyId === a.id}
                  onClick={() => handleCancel(a)}>
                  {busyId === a.id ? "..." : "Cancel"}
                </button>
              )}
            </div>
          ))
        )}
      </div>
    </div>
  );
}

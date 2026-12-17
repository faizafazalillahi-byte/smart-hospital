import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client.js";
import Alert from "../components/Alert.jsx";
import Spinner from "../components/Spinner.jsx";
import StatusBadge from "../components/StatusBadge.jsx";
import { btnDanger, btnPrimary, btnSecondary, cardCls, inputCls } from "../components/ui.js";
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
    if (!window.confirm(`Cancel token #${appt.token_no} (${appt.doctor_name})?`)) return;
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
        <h1 className="text-2xl font-bold">My Tokens</h1>
        <div className="flex gap-2">
          <button type="button" onClick={load} className={btnSecondary}>Refresh</button>
          <Link to="/doctors" className={btnPrimary}>New token</Link>
        </div>
      </div>

      <div className="mt-5 space-y-3">
        <Alert type="error">{error}</Alert>

        {items === null && !error ? (
          <Spinner />
        ) : items && items.length === 0 ? (
          <div className={`${cardCls} text-center text-slate-500`}>
            You have no tokens yet. <Link to="/doctors" className="font-semibold text-teal-700 hover:underline">Choose a doctor</Link>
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
              {a.status === "completed" && <FeedbackButton appointmentId={a.id} />}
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


function FeedbackButton({ appointmentId }) {
  const [open, setOpen] = useState(false);
  const [rating, setRating] = useState("5");
  const [comment, setComment] = useState("");
  const [done, setDone] = useState(false);
  const [error, setError] = useState("");

  if (done) return <span className="text-xs font-semibold text-green-700">Thank you for your feedback</span>;
  if (!open) return <button type="button" className={btnSecondary} onClick={() => setOpen(true)}>Rate visit</button>;

  async function send(e) {
    e.preventDefault();
    setError("");
    try {
      await api.giveFeedback({ appointment_id: appointmentId, rating: Number(rating), comment: comment.trim() || null });
      setDone(true);
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <form onSubmit={send} className="w-64 space-y-2" data-testid="feedback-form">
      <select aria-label="Rating" className={inputCls} value={rating} onChange={(e) => setRating(e.target.value)}>
        <option value="5">5 - Excellent</option>
        <option value="4">4 - Good</option>
        <option value="3">3 - Okay</option>
        <option value="2">2 - Poor</option>
        <option value="1">1 - Very poor</option>
      </select>
      <input aria-label="Comment" maxLength={500} placeholder="Comment (optional)" className={inputCls}
        value={comment} onChange={(e) => setComment(e.target.value)} />
      <button type="submit" className={btnPrimary}>Send feedback</button>
      <Alert type="error">{error}</Alert>
    </form>
  );
}

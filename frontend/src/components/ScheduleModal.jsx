import { useEffect, useState } from "react";
import { api } from "../api/client.js";
import Alert from "./Alert.jsx";
import { DAY_SHORT, formatTime } from "../utils/format.js";
import { btnDanger, btnPrimary, btnSecondary, inputCls, labelCls } from "./ui.js";

// A doctor's weekly working hours: list, add (one day or every day) and delete.
export default function ScheduleModal({ doctor, onClose, onChanged }) {
  const [schedules, setSchedules] = useState(doctor.schedules);
  const [day, setDay] = useState("all");
  const [start, setStart] = useState("09:00");
  const [end, setEnd] = useState("17:00");
  const [maxPatients, setMaxPatients] = useState("30");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const onKey = (e) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  async function refresh() {
    const fresh = await api.doctor(doctor.id);
    setSchedules(fresh.schedules);
    onChanged?.();
  }

  async function run(action) {
    setBusy(true);
    setError("");
    try {
      await action();
    } catch (err) {
      setError(err.message);
    } finally {
      await refresh().catch(() => {});
      setBusy(false);
    }
  }

  const add = (e) => {
    e.preventDefault();
    const days = day === "all" ? [0, 1, 2, 3, 4, 5, 6] : [Number(day)];
    return run(async () => {
      for (const d of days) {
        await api.addSchedule(doctor.id, { day_of_week: d, start_time: start, end_time: end, max_patients: Number(maxPatients) });
      }
    });
  };

  const sorted = [...schedules].sort((a, b) => a.day_of_week - b.day_of_week || a.start_time.localeCompare(b.start_time));

  return (
    <div className="fixed inset-0 z-30 flex items-start justify-center overflow-y-auto bg-slate-900/50 p-4"
      onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div role="dialog" aria-modal="true" aria-labelledby="schedule-title" data-testid="schedule-modal"
        className="my-6 w-full max-w-lg rounded-xl bg-white p-5 shadow-xl">
        <div className="flex items-start justify-between gap-3">
          <div>
            <h2 id="schedule-title" className="text-lg font-bold">Schedule: {doctor.name}</h2>
            <p className="text-sm text-slate-500">Working hours and the maximum tokens per day.</p>
          </div>
          <button type="button" onClick={onClose} className={btnSecondary}>Close</button>
        </div>

        <div className="mt-4">
          {sorted.length === 0 ? (
            <Alert type="warning">No hours are set yet, so patients cannot book this doctor.</Alert>
          ) : (
            <ul className="divide-y divide-slate-100 text-sm" data-testid="schedule-list">
              {sorted.map((s) => (
                <li key={s.id} className="flex items-center justify-between py-2">
                  <span>
                    <b>{DAY_SHORT[s.day_of_week]}</b> {formatTime(s.start_time)} – {formatTime(s.end_time)}
                    <span className="text-slate-500"> · max {s.max_patients}</span>
                  </span>
                  <button type="button" disabled={busy} className={btnDanger}
                    aria-label={`Delete ${DAY_SHORT[s.day_of_week]} ${formatTime(s.start_time)}`}
                    onClick={() => run(() => api.deleteSchedule(s.id))}>
                    Delete
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>

        <form onSubmit={add} className="mt-4 space-y-3 rounded-xl border border-slate-200 p-3">
          <div className="text-sm font-semibold">Add hours</div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label htmlFor="sc-day" className={labelCls}>Day</label>
              <select id="sc-day" className={inputCls} value={day} onChange={(e) => setDay(e.target.value)}>
                <option value="all">Every day</option>
                {DAY_SHORT.map((d, i) => <option key={d} value={i}>{d}</option>)}
              </select>
            </div>
            <div>
              <label htmlFor="sc-max" className={labelCls}>Max tokens</label>
              <input id="sc-max" type="number" required min={1} max={200} className={inputCls}
                value={maxPatients} onChange={(e) => setMaxPatients(e.target.value)} />
            </div>
            <div>
              <label htmlFor="sc-start" className={labelCls}>From</label>
              <input id="sc-start" type="time" required className={inputCls} value={start} onChange={(e) => setStart(e.target.value)} />
            </div>
            <div>
              <label htmlFor="sc-end" className={labelCls}>To</label>
              <input id="sc-end" type="time" required className={inputCls} value={end} onChange={(e) => setEnd(e.target.value)} />
            </div>
          </div>
          <Alert type="error">{error}</Alert>
          <button type="submit" disabled={busy} className={`${btnPrimary} w-full`}>Add hours</button>
        </form>
      </div>
    </div>
  );
}

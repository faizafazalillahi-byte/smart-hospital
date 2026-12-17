import { useState } from "react";
import { api } from "../api/client.js";
import { usePolling } from "../hooks/usePolling.js";
import Alert from "./Alert.jsx";
import Spinner from "./Spinner.jsx";
import { btnDanger, btnPrimary, btnSecondary, cardCls, inputCls } from "./ui.js";

const STATUS = {
  available: ["Free", "bg-green-100 text-green-800"],
  occupied: ["Occupied", "bg-red-100 text-red-700"],
  maintenance: ["Maintenance", "bg-slate-200 text-slate-600"],
};

// Bed list: give a bed to a patient and release it. canManage = admin (also maintenance and delete).
export default function BedBoard({ canManage = false }) {
  const resources = usePolling(() => api.resources(), 8000);
  const appts = usePolling(() => api.todayAppointments(), 8000);
  const [choice, setChoice] = useState({});
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const beds = (resources.data || []).filter((r) => r.type === "bed");
  const occupied = new Set(beds.filter((b) => b.patient).map((b) => b.patient.appointment_id));
  const candidates = (appts.data || [])
    .filter((a) => ["waiting", "in_consultation"].includes(a.status) && !occupied.has(a.id))
    .sort((a, b) => a.priority - b.priority || a.token_no - b.token_no);

  async function run(action) {
    setBusy(true);
    setError("");
    try {
      await action();
    } catch (e) {
      setError(e.message);
    } finally {
      await Promise.all([resources.reload(), appts.reload()]);
      setBusy(false);
    }
  }

  const free = beds.filter((b) => b.status === "available").length;

  return (
    <div className={cardCls} data-testid="bed-board">
      <div className="flex items-center justify-between">
        <h2 className="font-semibold">Beds</h2>
        <span className="text-sm text-slate-500">{free} free / {beds.length}</span>
      </div>
      <div className="mt-3 space-y-3">
        <Alert type="error">{error || resources.error}</Alert>
      </div>

      {resources.loading && !resources.data ? (
        <Spinner />
      ) : beds.length === 0 ? (
        <p className="mt-3 text-sm text-slate-500">There are no beds yet.{canManage && " Create a new bed above."}</p>
      ) : (
        <div className="mt-3 grid gap-3 sm:grid-cols-2">
          {beds.map((bed) => {
            const [label, cls] = STATUS[bed.status] || [bed.status, "bg-slate-100"];
            return (
              <div key={bed.id} className="rounded-xl border border-slate-200 p-3" data-testid="bed-card">
                <div className="flex items-center justify-between">
                  <span className="font-semibold">{bed.name}</span>
                  <span className={`rounded-full px-2.5 py-1 text-xs font-semibold ${cls}`}>{label}</span>
                </div>

                {bed.status === "occupied" && bed.patient && (
                  <div className="mt-2 flex items-center justify-between gap-2 text-sm">
                    <span>#{bed.patient.token_no} {bed.patient.patient_name}</span>
                    <button type="button" disabled={busy} className={btnSecondary}
                      onClick={() => run(() => api.releaseBed(bed.id))}>
                      Release
                    </button>
                  </div>
                )}

                {bed.status === "available" && (
                  <div className="mt-2 flex gap-2">
                    <select aria-label={`Select patient: ${bed.name}`} className={`${inputCls} !py-1.5`}
                      value={choice[bed.id] || ""} onChange={(e) => setChoice({ ...choice, [bed.id]: e.target.value })}>
                      <option value="">Select patient...</option>
                      {candidates.map((a) => (
                        <option key={a.id} value={a.id}>
                          #{a.token_no} {a.patient_name} ({a.doctor_name}){a.priority <= 2 ? " *" : ""}
                        </option>
                      ))}
                    </select>
                    <button type="button" disabled={busy || !choice[bed.id]} className={btnPrimary}
                      onClick={() => run(async () => {
                        await api.assignBed(bed.id, Number(choice[bed.id]));
                        setChoice({ ...choice, [bed.id]: "" });
                      })}>
                      Assign bed
                    </button>
                  </div>
                )}

                {canManage && bed.status !== "occupied" && (
                  <div className="mt-2 flex gap-2">
                    <button type="button" disabled={busy} className={btnSecondary}
                      onClick={() => run(() => api.updateResource(bed.id,
                        { status: bed.status === "maintenance" ? "available" : "maintenance" }))}>
                      {bed.status === "maintenance" ? "Mark available" : "Set to maintenance"}
                    </button>
                    <button type="button" disabled={busy} className={btnDanger}
                      onClick={() => window.confirm(`Delete ${bed.name}?`) && run(() => api.deleteResource(bed.id))}>
                      Delete
                    </button>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
      <p className="mt-3 text-xs text-slate-500">* More urgent patient (Critical/High). Give beds to them first.</p>
    </div>
  );
}

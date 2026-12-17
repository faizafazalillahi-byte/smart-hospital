import { useState } from "react";
import { api } from "../api/client.js";
import { useAuth } from "../context/AuthContext.jsx";
import { usePolling } from "../hooks/usePolling.js";
import Alert from "../components/Alert.jsx";
import BarChart from "../components/BarChart.jsx";
import BedBoard from "../components/BedBoard.jsx";
import LiveBar from "../components/LiveBar.jsx";
import ScheduleModal from "../components/ScheduleModal.jsx";
import Spinner from "../components/Spinner.jsx";
import PriorityBadge from "../components/PriorityBadge.jsx";
import StatusBadge from "../components/StatusBadge.jsx";
import Stat from "../components/Stat.jsx";
import { btnDanger, btnPrimary, btnSecondary, cardCls, inputCls, labelCls } from "../components/ui.js";
import { groupSchedules, todayStr } from "../utils/format.js";

const TABS = [["overview", "Overview"], ["doctors", "Doctors"], ["resources", "Rooms & Beds"], ["tokens", "Tokens & Patients"], ["users", "Users"]];

export default function AdminPanel() {
  const [tab, setTab] = useState("overview");
  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold">Admin Panel</h1>
        <p className="mt-1 text-sm text-slate-500">Hospital overview, doctors, rooms and beds, and users.</p>
      </div>
      <div className="flex gap-1 overflow-x-auto border-b border-slate-200" role="tablist">
        {TABS.map(([key, label]) => (
          <button key={key} type="button" role="tab" aria-selected={tab === key} onClick={() => setTab(key)}
            className={`whitespace-nowrap border-b-2 px-4 py-2 text-sm font-semibold ${
              tab === key ? "border-teal-600 text-teal-700" : "border-transparent text-slate-500 hover:text-slate-800"}`}>
            {label}
          </button>
        ))}
      </div>
      {tab === "overview" && <Overview />}
      {tab === "doctors" && <DoctorsTab />}
      {tab === "resources" && <ResourcesTab />}
      {tab === "tokens" && <TokensTab />}
      {tab === "users" && <UsersTab />}
    </div>
  );
}

/* ---------------- Overview ---------------- */
function Chip({ on, label }) {
  return (
    <span className={`rounded-full px-3 py-1 text-xs font-semibold ${on ? "bg-green-100 text-green-800" : "bg-slate-200 text-slate-600"}`}>
      {label}: {on ? "active" : "off (using fallback)"}
    </span>
  );
}

const PRIORITY_BAR = { Critical: "bg-red-600", High: "bg-orange-500", Medium: "bg-yellow-400", Low: "bg-green-500", Untriaged: "bg-slate-300" };

function Overview() {
  const [days, setDays] = useState(7);
  const q = usePolling(() => api.analytics(days), 10000, [days]);
  const d = q.data;

  if (q.loading && !d) return <Spinner />;
  if (!d) return <Alert type="error">{q.error}</Alert>;

  const k = d.kpis;
  const withData = d.hourly.filter((h) => h.count > 0).map((h) => h.hour);
  const from = Math.min(8, ...(withData.length ? withData : [8]));
  const to = Math.max(18, ...(withData.length ? withData : [18]));
  const hourly = d.hourly.filter((h) => h.hour >= from && h.hour <= to);
  const mixTotal = Object.values(d.priority_mix).reduce((a, b) => a + b, 0);
  const o = d.triage_oversight;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap gap-2">
          <Chip on={d.ai.wait_model} label="Wait-time AI" />
          <Chip on={d.ai.triage_model} label="Triage AI" />
        </div>
        <button type="button" className={btnSecondary} onClick={() => api.downloadCsv(days).catch((e) => window.alert(e.message))}>
          Download CSV
        </button>
        <label className="flex items-center gap-2 text-sm text-slate-600">
          Last
          <select className={`${inputCls} !w-auto !py-1`} value={days} onChange={(e) => setDays(Number(e.target.value))}
            aria-label="Days">
            <option value={7}>7 days</option><option value={14}>14 days</option><option value={30}>30 days</option>
          </select>
        </label>
      </div>
      <LiveBar updatedAt={q.updatedAt} onRefresh={q.reload} />
      <Alert type="error">{q.error}</Alert>

      <div>
        <h2 className="mb-2 font-semibold">Today</h2>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6" data-testid="kpis">
          <Stat label="Total tokens" value={k.total} tone="teal" />
          <Stat label="Waiting" value={k.waiting} tone="amber" />
          <Stat label="In consultation" value={k.in_consultation} tone="sky" />
          <Stat label="Completed" value={k.completed} tone="green" />
          <Stat label="No-show" value={k.no_show} tone="amber" />
          <Stat label="Cancelled" value={k.cancelled} tone="sky" />
        </div>
        <div className="mt-3 grid gap-3 sm:grid-cols-3">
          <div className={cardCls}>
            <div className="text-xs font-semibold uppercase text-slate-500">Online / Walk-in</div>
            <div className="mt-1 text-2xl font-extrabold" data-testid="source-split">{k.online} / {k.walkin}</div>
          </div>
          <div className={cardCls}>
            <div className="text-xs font-semibold uppercase text-slate-500">Average consultation time</div>
            <div className="mt-1 text-2xl font-extrabold" data-testid="avg-consult">
              {d.avg_consult_minutes != null ? `${d.avg_consult_minutes} min` : "-"}
            </div>
          </div>
          <div className={cardCls}>
            <div className="text-xs font-semibold uppercase text-slate-500">Average walk-in wait</div>
            <div className="mt-1 text-2xl font-extrabold" data-testid="avg-wait">
              {d.avg_walkin_wait_minutes != null ? `${d.avg_walkin_wait_minutes} min` : "-"}
            </div>
            <div className="text-xs text-slate-500">Arrival time is not recorded for online tokens.</div>
          </div>
        </div>
      </div>

      <FeedbackCard />

      <div className="grid gap-5 lg:grid-cols-2">
        <div className={cardCls}>
          <h2 className="font-semibold">Tokens, last {days} days</h2>
          <p className="mb-3 text-xs text-slate-500">Light = total, dark = completed</p>
          <BarChart testId="chart-days" items={d.per_day.map((p) => ({
            label: days > 7 ? p.date.slice(8) : p.date.slice(5), value: p.total, value2: p.completed,
            title: `${p.date}: ${p.total} tokens, ${p.completed} complete, ${p.no_show} no-show`,
          }))} />
        </div>
        <div className={cardCls}>
          <h2 className="font-semibold">Patients called in, by hour of day</h2>
          <p className="mb-3 text-xs text-slate-500">Total over the last {days} days</p>
          <BarChart testId="chart-hours" items={hourly.map((h) => ({ label: String(h.hour), value: h.count }))} />
        </div>
      </div>

      <div className={cardCls}>
        <h2 className="font-semibold">Doctor utilization (today)</h2>
        <div className="mt-3 overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="text-xs uppercase text-slate-500">
              <tr><th className="py-2 pr-3">Doctor</th><th className="py-2 pr-3">Completed</th><th className="py-2 pr-3">Waiting</th>
                <th className="py-2 pr-3">Actual avg</th><th className="py-2 pr-3">Configured avg</th><th className="py-2">Utilization</th></tr>
            </thead>
            <tbody>
              {d.doctors.map((doc) => (
                <tr key={doc.doctor_id} className="border-t border-slate-100" data-testid="util-row">
                  <td className="py-2 pr-3">{doc.name}<div className="text-xs text-slate-500">{doc.department}{!doc.is_available && " · on leave"}</div></td>
                  <td className="py-2 pr-3">{doc.completed}</td>
                  <td className="py-2 pr-3">{doc.waiting}</td>
                  <td className="py-2 pr-3">{doc.avg_consult_minutes != null ? `${doc.avg_consult_minutes} min` : "-"}</td>
                  <td className="py-2 pr-3">{doc.configured_avg_minutes} min</td>
                  <td className="w-40 py-2">
                    {doc.utilization_pct != null ? (
                      <div className="flex items-center gap-2">
                        <div className="h-2 flex-1 overflow-hidden rounded-full bg-slate-200">
                          <div className="h-full rounded-full bg-teal-600" style={{ width: `${doc.utilization_pct}%` }} />
                        </div>
                        <span className="w-10 text-right text-xs">{doc.utilization_pct}%</span>
                      </div>
                    ) : "-"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="mt-2 text-xs text-slate-500">Utilization = time spent consulting / scheduled time so far today.</p>
      </div>

      <div className="grid gap-5 lg:grid-cols-2">
        <div className={cardCls}>
          <h2 className="font-semibold">Today's patients by priority</h2>
          <div className="mt-3 space-y-2" data-testid="priority-mix">
            {Object.entries(d.priority_mix).map(([name, n]) => (
              <div key={name} className="flex items-center gap-2 text-sm">
                <span className="w-20 text-slate-600">{name}</span>
                <div className="h-3 flex-1 overflow-hidden rounded-full bg-slate-100">
                  <div className={`h-full rounded-full ${PRIORITY_BAR[name]}`} style={{ width: mixTotal ? `${(n / mixTotal) * 100}%` : 0 }} />
                </div>
                <span className="w-6 text-right font-semibold">{n}</span>
              </div>
            ))}
          </div>
        </div>
        <div className={cardCls}>
          <h2 className="font-semibold">AI oversight (last {days} days)</h2>
          <div className="mt-3 grid grid-cols-3 gap-3 text-center" data-testid="oversight">
            <div className="rounded-xl bg-violet-50 p-3"><div className="text-2xl font-extrabold text-violet-700">{o.assessments}</div><div className="text-xs font-semibold uppercase text-violet-700/80">AI triages</div></div>
            <div className="rounded-xl bg-amber-50 p-3"><div className="text-2xl font-extrabold text-amber-700">{o.overrides}</div><div className="text-xs font-semibold uppercase text-amber-700/80">Changed by staff</div></div>
            <div className="rounded-xl bg-slate-100 p-3"><div className="text-2xl font-extrabold">{o.override_rate_pct != null ? `${o.override_rate_pct}%` : "-"}</div><div className="text-xs font-semibold uppercase text-slate-600">Disagreement</div></div>
          </div>
          <p className="mt-3 text-sm text-slate-600">
            Made more urgent: <b>{o.upgraded}</b> · Made less urgent: <b>{o.downgraded}</b>
          </p>
          <p className="mt-1 text-xs text-slate-500">A high disagreement rate means the AI needs improvement.</p>
        </div>
      </div>

      <div className="grid gap-3 sm:grid-cols-2">
        {[["Beds", d.resources.beds], ["Rooms", d.resources.rooms]].map(([name, r]) => (
          <div key={name} className={cardCls}>
            <h2 className="font-semibold">{name}</h2>
            <p className="mt-1 text-sm text-slate-600">
              Total {r.total} · Free <b>{r.available}</b>
              {name === "Beds" && <> · Occupied <b>{r.occupied}</b></>} · Maintenance {r.maintenance}
            </p>
          </div>
        ))}
      </div>
    </div>
  );
}

/* ---------------- Doctors ---------------- */
function useAction() {
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  async function run(fn, message) {
    setError(""); setNotice("");
    try {
      await fn();
      if (message) setNotice(message);
      return true;
    } catch (e) {
      setError(e.message);
      return false;
    }
  }
  return { error, notice, run };
}

const emptyDoctor = { name: "", email: "", password: "", department_id: "", room_id: "", avg_consult_minutes: "10", specialization: "" };

function DoctorsTab() {
  const { user } = useAuth();
  const doctors = usePolling(() => api.doctors(null, user.hospital_id), 15000);
  const departments = usePolling(() => api.departments(), 30000);
  const resources = usePolling(() => api.resources(), 15000);
  const [form, setForm] = useState(emptyDoctor);
  const [deptName, setDeptName] = useState("");
  const [avgEdit, setAvgEdit] = useState({});
  const [scheduleFor, setScheduleFor] = useState(null);
  const [specEdit, setSpecEdit] = useState({});
  const act = useAction();

  const rooms = (resources.data || []).filter((r) => r.type === "room");
  const freeRooms = rooms.filter((r) => !r.doctor_name);
  const set = (f) => (e) => setForm({ ...form, [f]: e.target.value });

  async function createDoctor(e) {
    e.preventDefault();
    const ok = await act.run(() => api.createDoctorAccount({
      name: form.name.trim(), email: form.email.trim(), password: form.password,
      department_id: Number(form.department_id),
      room_id: form.room_id ? Number(form.room_id) : null,
      avg_consult_minutes: Number(form.avg_consult_minutes),
      specialization: form.specialization.trim() || null,
    }), `Doctor "${form.name.trim()}" created. Use "Edit schedule" to set their working hours.`);
    if (ok) {
      setForm(emptyDoctor);
      await Promise.all([doctors.reload(), resources.reload()]);
    }
  }

  async function createDept(e) {
    e.preventDefault();
    const ok = await act.run(() => api.createDepartment(deptName.trim()), `Department "${deptName.trim()}" created.`);
    if (ok) { setDeptName(""); departments.reload(); }
  }

  async function change(doc, body, message) {
    if (await act.run(() => api.updateDoctor(doc.id, body), message)) {
      await Promise.all([doctors.reload(), resources.reload()]);
    }
  }

  return (
    <div className="space-y-5">
      <Alert type="error">{act.error}</Alert>
      <Alert type="success">{act.notice}</Alert>

      <div className={cardCls}>
        <h2 className="font-semibold">Doctors</h2>
        {doctors.loading && !doctors.data ? <Spinner /> : (
          <div className="mt-3 overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="text-xs uppercase text-slate-500">
                <tr><th className="py-2 pr-3">Doctor</th><th className="py-2 pr-3">Room</th><th className="py-2 pr-3">Average consult (min)</th><th className="py-2 pr-3">Specialization</th><th className="py-2 pr-3">Hours</th><th className="py-2">Status</th></tr>
              </thead>
              <tbody>
                {(doctors.data || []).map((doc) => (
                  <tr key={doc.id} className="border-t border-slate-100" data-testid="doctor-row">
                    <td className="py-2 pr-3">{doc.name}<div className="text-xs text-slate-500">{doc.department_name}</div></td>
                    <td className="py-2 pr-3">
                      <select aria-label={`Room: ${doc.name}`} className={`${inputCls} !py-1.5`}
                        value={doc.room_id ?? ""} onChange={(e) => change(doc,
                          { room_id: e.target.value ? Number(e.target.value) : null }, "Room updated.")}>
                        <option value="">None</option>
                        {rooms.filter((r) => !r.doctor_name || r.id === doc.room_id).map((r) => (
                          <option key={r.id} value={r.id}>{r.name}</option>
                        ))}
                      </select>
                    </td>
                    <td className="py-2 pr-3">
                      <div className="flex gap-2">
                        <input aria-label={`Average: ${doc.name}`} type="number" min={1} max={120} className={`${inputCls} !w-20 !py-1.5`}
                          value={avgEdit[doc.id] ?? doc.avg_consult_minutes}
                          onChange={(e) => setAvgEdit({ ...avgEdit, [doc.id]: e.target.value })} />
                        <button type="button" className={btnSecondary}
                          disabled={avgEdit[doc.id] === undefined || Number(avgEdit[doc.id]) === doc.avg_consult_minutes}
                          onClick={() => change(doc, { avg_consult_minutes: Number(avgEdit[doc.id]) }, "Average consultation time updated.")}>
                          Save
                        </button>
                      </div>
                    </td>
                    <td className="py-2 pr-3">
                      <div className="flex gap-2">
                        <input aria-label={`Specialization: ${doc.name}`} maxLength={120} className={`${inputCls} !w-40 !py-1.5`}
                          value={specEdit[doc.id] ?? (doc.specialization || "")}
                          onChange={(e) => setSpecEdit({ ...specEdit, [doc.id]: e.target.value })} />
                        <button type="button" className={btnSecondary}
                          disabled={specEdit[doc.id] === undefined || specEdit[doc.id].trim() === (doc.specialization || "")}
                          onClick={() => change(doc, { specialization: specEdit[doc.id] }, "Specialization updated.")}>
                          Save
                        </button>
                      </div>
                    </td>
                    <td className="py-2 pr-3" data-testid="hours-cell">
                      {doc.schedules.length === 0 ? (
                        <span className="text-xs font-semibold text-amber-700">No hours set</span>
                      ) : (
                        groupSchedules(doc.schedules).map((g) => <div key={g.time} className="text-xs">{g.days}: {g.time}</div>)
                      )}
                      <button type="button" className="mt-1 text-xs font-semibold text-teal-700 underline"
                        onClick={() => setScheduleFor(doc)}>
                        Edit schedule
                      </button>
                    </td>
                    <td className="py-2">
                      <span className={`rounded-full px-2.5 py-1 text-xs font-semibold ${doc.is_available ? "bg-green-100 text-green-800" : "bg-red-100 text-red-700"}`}>
                        {doc.is_available ? "Available" : "On leave"}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <p className="mt-2 text-xs text-slate-500">
          A room can be assigned to only one doctor. Use "Edit schedule" to set working hours.
        </p>
      </div>

      {scheduleFor && (
        <ScheduleModal doctor={scheduleFor} onClose={() => setScheduleFor(null)} onChanged={doctors.reload} />
      )}

      <div className="grid gap-5 lg:grid-cols-3">
        <form onSubmit={createDoctor} className={`${cardCls} space-y-3 lg:col-span-2`}>
          <h2 className="font-semibold">New doctor</h2>
          <div className="grid gap-3 sm:grid-cols-2">
            <div><label htmlFor="nd-name" className={labelCls}>Name</label>
              <input id="nd-name" required minLength={2} className={inputCls} value={form.name} onChange={set("name")} /></div>
            <div><label htmlFor="nd-email" className={labelCls}>Email</label>
              <input id="nd-email" type="email" required className={inputCls} value={form.email} onChange={set("email")} /></div>
            <div><label htmlFor="nd-pass" className={labelCls}>Password (6+ characters)</label>
              <input id="nd-pass" type="password" required minLength={6} maxLength={64} className={inputCls} value={form.password} onChange={set("password")} /></div>
            <div className="sm:col-span-2"><label htmlFor="nd-spec" className={labelCls}>Specialization (optional)</label>
              <input id="nd-spec" maxLength={120} placeholder="e.g. Heart specialist" className={inputCls} value={form.specialization} onChange={set("specialization")} /></div>
            <div><label htmlFor="nd-avg" className={labelCls}>Average consult (min)</label>
              <input id="nd-avg" type="number" required min={1} max={120} className={inputCls} value={form.avg_consult_minutes} onChange={set("avg_consult_minutes")} /></div>
            <div><label htmlFor="nd-dept" className={labelCls}>Department</label>
              <select id="nd-dept" required className={inputCls} value={form.department_id} onChange={set("department_id")}>
                <option value="">Select...</option>
                {(departments.data || []).map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}
              </select></div>
            <div><label htmlFor="nd-room" className={labelCls}>Room (optional)</label>
              <select id="nd-room" className={inputCls} value={form.room_id} onChange={set("room_id")}>
                <option value="">None</option>
                {freeRooms.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
              </select></div>
          </div>
          <button type="submit" className={btnPrimary}>Create doctor</button>
        </form>

        <form onSubmit={createDept} className={`${cardCls} space-y-3`}>
          <h2 className="font-semibold">New department</h2>
          <div><label htmlFor="dept-name" className={labelCls}>Name</label>
            <input id="dept-name" required minLength={2} className={inputCls} value={deptName} onChange={(e) => setDeptName(e.target.value)} /></div>
          <button type="submit" className={btnPrimary}>Create department</button>
        </form>
      </div>
    </div>
  );
}

/* ---------------- Rooms aur Beds ---------------- */
function ResourcesTab() {
  const resources = usePolling(() => api.resources(), 10000);
  const [name, setName] = useState("");
  const [type, setType] = useState("bed");
  const act = useAction();
  const rooms = (resources.data || []).filter((r) => r.type === "room");

  async function create(e) {
    e.preventDefault();
    if (await act.run(() => api.createResource(name.trim(), type), `${type === "bed" ? "Bed" : "Room"} "${name.trim()}" created.`)) {
      setName("");
      resources.reload();
    }
  }

  return (
    <div className="space-y-5">
      <form onSubmit={create} className={`${cardCls} flex flex-wrap items-end gap-3`}>
        <div className="min-w-40 flex-1"><label htmlFor="res-name" className={labelCls}>New room or bed name</label>
          <input id="res-name" required minLength={2} placeholder="e.g. Bed 7" className={inputCls} value={name} onChange={(e) => setName(e.target.value)} /></div>
        <div><label htmlFor="res-type" className={labelCls}>Type</label>
          <select id="res-type" className={inputCls} value={type} onChange={(e) => setType(e.target.value)}>
            <option value="bed">Bed</option><option value="room">Room</option></select></div>
        <button type="submit" className={btnPrimary}>Create</button>
      </form>
      <Alert type="error">{act.error}</Alert>
      <Alert type="success">{act.notice}</Alert>

      <div className={cardCls}>
        <h2 className="font-semibold">Rooms</h2>
        {rooms.length === 0 ? <p className="mt-2 text-sm text-slate-500">No rooms yet.</p> : (
          <div className="mt-3 overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="text-xs uppercase text-slate-500"><tr><th className="py-2 pr-3">Room</th><th className="py-2 pr-3">Doctor</th><th className="py-2 pr-3">Status</th><th className="py-2" /></tr></thead>
              <tbody>
                {rooms.map((r) => (
                  <tr key={r.id} className="border-t border-slate-100" data-testid="room-row">
                    <td className="py-2 pr-3">{r.name}</td>
                    <td className="py-2 pr-3">{r.doctor_name || <span className="text-slate-400">none</span>}</td>
                    <td className="py-2 pr-3">{r.status === "maintenance" ? "Maintenance" : "Available"}</td>
                    <td className="space-x-2 whitespace-nowrap py-2 text-right">
                      <button type="button" className={btnSecondary}
                        onClick={() => act.run(async () => { await api.updateResource(r.id, { status: r.status === "maintenance" ? "available" : "maintenance" }); resources.reload(); })}>
                        {r.status === "maintenance" ? "Mark available" : "Maintenance"}
                      </button>
                      <button type="button" className={btnDanger}
                        onClick={() => window.confirm(`Delete ${r.name}?`) && act.run(async () => { await api.deleteResource(r.id); resources.reload(); })}>
                        Delete
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <BedBoard canManage />
    </div>
  );
}

/* ---------------- Users ---------------- */
function UsersTab() {
  const users = usePolling(() => api.users(), 20000);
  const [form, setForm] = useState({ name: "", email: "", password: "", role: "reception" });
  const act = useAction();
  const set = (f) => (e) => setForm({ ...form, [f]: e.target.value });

  async function create(e) {
    e.preventDefault();
    if (await act.run(() => api.createStaff({ ...form, name: form.name.trim(), email: form.email.trim() }),
      `Account "${form.name.trim()}" created.`)) {
      setForm({ name: "", email: "", password: "", role: "reception" });
      users.reload();
    }
  }

  return (
    <div className="grid gap-5 lg:grid-cols-3">
      <div className={`${cardCls} lg:col-span-2`}>
        <h2 className="font-semibold">All users ({users.data ? users.data.length : "..."})</h2>
        <div className="mt-3 max-h-96 overflow-auto">
          <table className="w-full text-left text-sm">
            <thead className="text-xs uppercase text-slate-500"><tr><th className="py-2 pr-3">Name</th><th className="py-2 pr-3">Email</th><th className="py-2">Role</th></tr></thead>
            <tbody>
              {(users.data || []).map((u) => (
                <tr key={u.id} className="border-t border-slate-100" data-testid="user-row">
                  <td className="py-2 pr-3">{u.name}</td><td className="py-2 pr-3">{u.email}</td>
                  <td className="py-2 capitalize">{u.role}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
      <form onSubmit={create} className={`${cardCls} space-y-3`}>
        <h2 className="font-semibold">New staff account</h2>
        <div><label htmlFor="u-name" className={labelCls}>Name</label>
          <input id="u-name" required minLength={2} className={inputCls} value={form.name} onChange={set("name")} /></div>
        <div><label htmlFor="u-email" className={labelCls}>Email</label>
          <input id="u-email" type="email" required className={inputCls} value={form.email} onChange={set("email")} /></div>
        <div><label htmlFor="u-pass" className={labelCls}>Password (6+ characters)</label>
          <input id="u-pass" type="password" required minLength={6} maxLength={64} className={inputCls} value={form.password} onChange={set("password")} /></div>
        <div><label htmlFor="u-role" className={labelCls}>Role</label>
          <select id="u-role" className={inputCls} value={form.role} onChange={set("role")}>
            <option value="reception">Reception</option><option value="admin">Admin</option></select></div>
        <Alert type="error">{act.error}</Alert>
        <Alert type="success">{act.notice}</Alert>
        <button type="submit" className={`${btnPrimary} w-full`}>Create account</button>
        <p className="text-xs text-slate-500">Doctor accounts are created in the Doctors tab (together with their profile).</p>
      </form>
    </div>
  );
}


function FeedbackCard() {
  const q = usePolling(() => api.feedbackSummary(), 20000);
  const d = q.data;
  return (
    <div className={cardCls} data-testid="feedback-card">
      <h2 className="font-semibold">Patient feedback</h2>
      {!d ? <Spinner /> : d.count === 0 ? (
        <p className="mt-2 text-sm text-slate-500">No feedback yet. Patients can rate a visit after the consultation.</p>
      ) : (
        <div className="mt-2 space-y-3 text-sm">
          <p>Average <b className="text-lg">{d.average}</b> / 5 from {d.count} visit(s)</p>
          <ul className="space-y-1">
            {d.per_doctor.filter((x) => x.count > 0).map((x) => (
              <li key={x.doctor}>{x.doctor}: <b>{x.average}</b> ({x.count})</li>
            ))}
          </ul>
          {d.recent_comments.length > 0 && (
            <div>
              <div className="font-semibold">Recent comments</div>
              <ul className="mt-1 space-y-1 text-slate-600">
                {d.recent_comments.map((c, i) => <li key={i}>"{c.comment}" ({c.rating}/5)</li>)}
              </ul>
            </div>
          )}
        </div>
      )}
    </div>
  );
}


/* ---------------- Tokens & Patients ---------------- */
function TokensTab() {
  const [day, setDay] = useState(todayStr());
  const tokens = usePolling(() => api.appointmentsOn(day), 10000, [day]);
  const patients = usePolling(() => api.adminPatients(), 30000);
  const act = useAction();
  const rows = tokens.data || [];

  return (
    <div className="space-y-5">
      <Alert type="error">{act.error}</Alert>
      <Alert type="success">{act.notice}</Alert>

      <div className={cardCls}>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="font-semibold">Tokens ({rows.length})</h2>
          <label className="flex items-center gap-2 text-sm text-slate-600">
            Date
            <input type="date" aria-label="Token date" className={`${inputCls} !w-auto !py-1`} value={day}
              onChange={(e) => setDay(e.target.value)} />
          </label>
        </div>
        {tokens.loading && !tokens.data ? <Spinner /> : rows.length === 0 ? (
          <p className="mt-3 text-sm text-slate-500">No tokens on this day.</p>
        ) : (
          <div className="mt-3 overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="text-xs uppercase text-slate-500">
                <tr>
                  <th className="py-2 pr-3">Token</th><th className="py-2 pr-3">Patient</th>
                  <th className="py-2 pr-3">Doctor</th><th className="py-2 pr-3">Source</th>
                  <th className="py-2 pr-3">Status</th><th className="py-2 pr-3">Priority</th><th className="py-2" />
                </tr>
              </thead>
              <tbody>
                {rows.map((t) => (
                  <tr key={t.id} className="border-t border-slate-100" data-testid="token-row">
                    <td className="py-2 pr-3 font-bold text-teal-700">#{t.token_no}</td>
                    <td className="py-2 pr-3">{t.patient_name}</td>
                    <td className="py-2 pr-3">{t.doctor_name}</td>
                    <td className="py-2 pr-3">{t.source === "walkin" ? "Walk-in" : "Online"}</td>
                    <td className="py-2 pr-3"><StatusBadge status={t.status} /></td>
                    <td className="py-2 pr-3"><PriorityBadge priority={t.priority} /></td>
                    <td className="py-2 text-right">
                      {t.status === "waiting" && (
                        <button type="button" className={btnDanger}
                          onClick={() => window.confirm(`Cancel token #${t.token_no} (${t.patient_name})?`) &&
                            act.run(async () => { await api.cancelAppointment(t.id); tokens.reload(); }, `Token #${t.token_no} cancelled.`)}>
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

      <div className={cardCls}>
        <h2 className="font-semibold">Patients of this hospital ({(patients.data || []).length})</h2>
        <p className="mt-1 text-xs text-slate-500">Walk-in patients have no login, so each walk-in visit is listed as a separate patient.</p>
        {(patients.data || []).length === 0 ? (
          <p className="mt-3 text-sm text-slate-500">No patients yet.</p>
        ) : (
          <div className="mt-3 max-h-96 overflow-auto">
            <table className="w-full text-left text-sm">
              <thead className="text-xs uppercase text-slate-500">
                <tr><th className="py-2 pr-3">Name</th><th className="py-2 pr-3">Age</th><th className="py-2 pr-3">Gender</th>
                  <th className="py-2 pr-3">Phone</th><th className="py-2">Visits</th></tr>
              </thead>
              <tbody>
                {patients.data.map((pt) => (
                  <tr key={pt.id} className="border-t border-slate-100" data-testid="patient-row">
                    <td className="py-2 pr-3">{pt.name}</td>
                    <td className="py-2 pr-3">{pt.age}</td>
                    <td className="py-2 pr-3 capitalize">{pt.gender}</td>
                    <td className="py-2 pr-3">{pt.phone}</td>
                    <td className="py-2">{pt.visits}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}

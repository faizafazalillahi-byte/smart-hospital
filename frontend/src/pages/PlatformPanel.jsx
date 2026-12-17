import { useState } from "react";
import { api } from "../api/client.js";
import { usePolling } from "../hooks/usePolling.js";
import Alert from "../components/Alert.jsx";
import LiveBar from "../components/LiveBar.jsx";
import Spinner from "../components/Spinner.jsx";
import Stat from "../components/Stat.jsx";
import { btnPrimary, btnSecondary, cardCls, inputCls, labelCls } from "../components/ui.js";

// Platform admin: saare hospitals ek jagah. Naya hospital banana, uska admin banana, aur band/chalu karna.
export default function PlatformPanel() {
  const [tab, setTab] = useState("overview");
  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold">Platform Admin</h1>
        <p className="mt-1 text-sm text-slate-500">
          All hospitals on this platform. Create a hospital, add its admin, and turn it on or off.
        </p>
      </div>
      <div className="flex gap-1 border-b border-slate-200" role="tablist">
        {[["overview", "Overview"], ["hospitals", "Hospitals"]].map(([key, label]) => (
          <button key={key} type="button" role="tab" aria-selected={tab === key} onClick={() => setTab(key)}
            className={`border-b-2 px-4 py-2 text-sm font-semibold ${
              tab === key ? "border-teal-600 text-teal-700" : "border-transparent text-slate-500 hover:text-slate-800"}`}>
            {label}
          </button>
        ))}
      </div>
      {tab === "overview" ? <Overview /> : <Hospitals />}
    </div>
  );
}

function Overview() {
  const q = usePolling(() => api.platform.overview(), 15000);
  if (q.loading && !q.data) return <Spinner />;
  const rows = q.data || [];
  const totals = rows.reduce(
    (t, h) => ({ doctors: t.doctors + h.doctors, tokens: t.tokens + h.tokens_today, waiting: t.waiting + h.waiting_now }),
    { doctors: 0, tokens: 0, waiting: 0 });

  return (
    <div className="space-y-5">
      <LiveBar updatedAt={q.updatedAt} onRefresh={q.reload} />
      <Alert type="error">{q.error}</Alert>
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <Stat label="Hospitals" value={rows.length} tone="teal" />
        <Stat label="Doctors" value={totals.doctors} tone="sky" />
        <Stat label="Tokens today" value={totals.tokens} tone="amber" />
        <Stat label="Waiting now" value={totals.waiting} tone="green" />
      </div>
      <div className={cardCls}>
        <h2 className="font-semibold">Hospitals</h2>
        <div className="mt-3 overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="text-xs uppercase text-slate-500">
              <tr>
                <th className="py-2 pr-3">Hospital</th><th className="py-2 pr-3">Status</th>
                <th className="py-2 pr-3">Doctors</th><th className="py-2 pr-3">Staff</th>
                <th className="py-2 pr-3">Beds free</th><th className="py-2 pr-3">Tokens today</th>
                <th className="py-2 pr-3">Completed</th><th className="py-2">Admins</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((h) => (
                <tr key={h.id} className="border-t border-slate-100" data-testid="platform-row">
                  <td className="py-2 pr-3">
                    <div className="font-semibold">{h.name}</div>
                    <div className="text-xs text-slate-500">{h.city}</div>
                  </td>
                  <td className="py-2 pr-3">{h.is_active ? "Open" : "Closed"}</td>
                  <td className="py-2 pr-3">{h.doctors}</td>
                  <td className="py-2 pr-3">{h.staff}</td>
                  <td className="py-2 pr-3">{h.beds_free} / {h.beds_total}</td>
                  <td className="py-2 pr-3">{h.tokens_today}</td>
                  <td className="py-2 pr-3">{h.completed_today}</td>
                  <td className="py-2 text-xs">
                    {h.admins.length === 0 ? <span className="text-amber-700">No admin yet</span> : h.admins.map((a) => (
                      <div key={a.email}>{a.name} ({a.email})</div>
                    ))}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

const emptyHospital = { name: "", city: "Daska", phone: "", address: "" };
const emptyAdmin = { name: "", email: "", password: "" };

function Hospitals() {
  const list = usePolling(() => api.platform.hospitals(), 15000);
  const [form, setForm] = useState(emptyHospital);
  const [adminFor, setAdminFor] = useState(null);
  const [adminForm, setAdminForm] = useState(emptyAdmin);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);

  async function run(fn, message) {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await fn();
      if (message) setNotice(message);
      await list.reload();
      return true;
    } catch (e) {
      setError(e.message);
      return false;
    } finally {
      setBusy(false);
    }
  }

  async function createHospital(e) {
    e.preventDefault();
    const name = form.name.trim();
    if (await run(() => api.platform.create({
      name, city: form.city.trim(), phone: form.phone.trim() || null, address: form.address.trim() || null,
    }), `Hospital "${name}" created. Now add its admin.`)) {
      setForm(emptyHospital);
    }
  }

  async function addAdmin(e, hospital) {
    e.preventDefault();
    if (await run(() => api.platform.addAdmin(hospital.id, {
      name: adminForm.name.trim(), email: adminForm.email.trim(), password: adminForm.password,
    }), `Admin added to ${hospital.name}.`)) {
      setAdminForm(emptyAdmin);
      setAdminFor(null);
    }
  }

  return (
    <div className="space-y-5">
      <Alert type="error">{error}</Alert>
      <Alert type="success">{notice}</Alert>

      <form onSubmit={createHospital} className={`${cardCls} grid gap-3 sm:grid-cols-2`}>
        <h2 className="font-semibold sm:col-span-2">New hospital</h2>
        <div><label htmlFor="h-name" className={labelCls}>Hospital name</label>
          <input id="h-name" required minLength={2} maxLength={150} className={inputCls} value={form.name}
            onChange={(e) => setForm({ ...form, name: e.target.value })} /></div>
        <div><label htmlFor="h-city" className={labelCls}>City</label>
          <input id="h-city" required minLength={2} maxLength={80} className={inputCls} value={form.city}
            onChange={(e) => setForm({ ...form, city: e.target.value })} /></div>
        <div><label htmlFor="h-phone" className={labelCls}>Phone (optional)</label>
          <input id="h-phone" maxLength={30} className={inputCls} value={form.phone}
            onChange={(e) => setForm({ ...form, phone: e.target.value })} /></div>
        <div><label htmlFor="h-address" className={labelCls}>Address (optional)</label>
          <input id="h-address" maxLength={250} className={inputCls} value={form.address}
            onChange={(e) => setForm({ ...form, address: e.target.value })} /></div>
        <div className="sm:col-span-2">
          <button type="submit" disabled={busy} className={btnPrimary}>Create hospital</button>
        </div>
      </form>

      {list.loading && !list.data ? <Spinner /> : (
        <div className="space-y-3">
          {(list.data || []).map((h) => (
            <div key={h.id} className={cardCls} data-testid="hospital-card">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <div className="font-semibold">{h.name}</div>
                  <div className="text-sm text-slate-500">
                    {h.city}{h.phone ? ` · ${h.phone}` : ""} · {h.doctors_count} doctor(s)
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <span className={`rounded-full px-2.5 py-1 text-xs font-semibold ${
                    h.is_active ? "bg-green-100 text-green-800" : "bg-red-100 text-red-700"}`}>
                    {h.is_active ? "Open for bookings" : "Closed"}
                  </span>
                  <button type="button" disabled={busy} className={btnSecondary}
                    onClick={() => run(() => api.platform.update(h.id, { is_active: !h.is_active }),
                      `${h.name} is now ${h.is_active ? "closed" : "open"}.`)}>
                    {h.is_active ? "Close hospital" : "Open hospital"}
                  </button>
                  <button type="button" className={btnSecondary}
                    onClick={() => { setAdminFor(adminFor === h.id ? null : h.id); setAdminForm(emptyAdmin); }}>
                    Add admin
                  </button>
                </div>
              </div>

              {adminFor === h.id && (
                <form onSubmit={(e) => addAdmin(e, h)} className="mt-4 grid gap-3 rounded-xl border border-slate-200 p-3 sm:grid-cols-3">
                  <div><label htmlFor={`a-name-${h.id}`} className={labelCls}>Admin name</label>
                    <input id={`a-name-${h.id}`} required minLength={2} className={inputCls} value={adminForm.name}
                      onChange={(e) => setAdminForm({ ...adminForm, name: e.target.value })} /></div>
                  <div><label htmlFor={`a-email-${h.id}`} className={labelCls}>Email</label>
                    <input id={`a-email-${h.id}`} type="email" required className={inputCls} value={adminForm.email}
                      onChange={(e) => setAdminForm({ ...adminForm, email: e.target.value })} /></div>
                  <div><label htmlFor={`a-pass-${h.id}`} className={labelCls}>Password (6+ characters)</label>
                    <input id={`a-pass-${h.id}`} type="password" required minLength={6} maxLength={64} className={inputCls}
                      value={adminForm.password} onChange={(e) => setAdminForm({ ...adminForm, password: e.target.value })} /></div>
                  <div className="sm:col-span-3">
                    <button type="submit" disabled={busy} className={btnPrimary}>Create admin for {h.name}</button>
                  </div>
                </form>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

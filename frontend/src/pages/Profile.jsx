import { useEffect, useState } from "react";
import { api } from "../api/client.js";
import { useAuth } from "../context/AuthContext.jsx";
import Alert from "../components/Alert.jsx";
import Spinner from "../components/Spinner.jsx";
import { btnPrimary, cardCls, inputCls, labelCls } from "../components/ui.js";

export default function Profile() {
  const { refresh } = useAuth();
  const [form, setForm] = useState(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.patientProfile()
      .then((p) => setForm({ name: p.name, age: String(p.age), gender: p.gender, phone: p.phone, email: p.email }))
      .catch((e) => setError(e.message));
  }, []);

  if (!form) return error ? <Alert type="error">{error}</Alert> : <Spinner />;

  const set = (field) => (e) => setForm({ ...form, [field]: e.target.value });

  async function save(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await api.updatePatientProfile({
        name: form.name.trim(), age: Number(form.age), gender: form.gender, phone: form.phone.trim(),
      });
      await refresh();
      setNotice("Profile saved.");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mx-auto max-w-md">
      <div className={cardCls}>
        <h1 className="text-xl font-bold">My profile</h1>
        <p className="mb-5 mt-1 text-sm text-slate-500">Your email is used to log in, so it cannot be changed here.</p>
        <form onSubmit={save} className="space-y-4">
          <div>
            <label htmlFor="pf-email" className={labelCls}>Email</label>
            <input id="pf-email" disabled className={inputCls} value={form.email} />
          </div>
          <div>
            <label htmlFor="pf-name" className={labelCls}>Full name</label>
            <input id="pf-name" required minLength={2} maxLength={100} className={inputCls} value={form.name} onChange={set("name")} />
          </div>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label htmlFor="pf-age" className={labelCls}>Age</label>
              <input id="pf-age" type="number" required min={0} max={120} className={inputCls} value={form.age} onChange={set("age")} />
            </div>
            <div>
              <label htmlFor="pf-gender" className={labelCls}>Gender</label>
              <select id="pf-gender" className={inputCls} value={form.gender} onChange={set("gender")}>
                <option value="male">Male</option>
                <option value="female">Female</option>
                <option value="other">Other</option>
              </select>
            </div>
          </div>
          <div>
            <label htmlFor="pf-phone" className={labelCls}>Phone number</label>
            <input id="pf-phone" type="tel" required minLength={7} maxLength={20} className={inputCls} value={form.phone} onChange={set("phone")} />
          </div>
          <Alert type="error">{error}</Alert>
          <Alert type="success">{notice}</Alert>
          <button type="submit" disabled={busy} className={`${btnPrimary} w-full`}>{busy ? "Saving..." : "Save changes"}</button>
        </form>
      </div>
    </div>
  );
}

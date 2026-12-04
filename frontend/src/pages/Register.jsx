import { useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { api } from "../api/client.js";
import { useAuth, homeFor } from "../context/AuthContext.jsx";
import Alert from "../components/Alert.jsx";
import { btnPrimary, cardCls, inputCls, labelCls } from "../components/ui.js";

export default function Register() {
  const { user, login } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({
    name: "", email: "", password: "", age: "", gender: "male", phone: "",
  });
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  if (user) return <Navigate to={homeFor(user.role)} replace />;

  const set = (field) => (e) => setForm({ ...form, [field]: e.target.value });

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      await api.register({
        name: form.name.trim(),
        email: form.email.trim(),
        password: form.password,
        age: Number(form.age),
        gender: form.gender,
        phone: form.phone.trim(),
      });
      // Account ban gaya, ab khud login kar dein
      const loggedIn = await login(form.email.trim(), form.password);
      navigate(homeFor(loggedIn.role), { replace: true });
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="mx-auto max-w-md">
      <div className={cardCls}>
        <h1 className="text-xl font-bold">Patient Register</h1>
        <p className="mb-5 mt-1 text-sm text-slate-500">Token lene ke liye account banayein.</p>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label htmlFor="name" className={labelCls}>Poora naam</label>
            <input id="name" required minLength={2} maxLength={100} className={inputCls}
              value={form.name} onChange={set("name")} />
          </div>
          <div>
            <label htmlFor="email" className={labelCls}>Email</label>
            <input id="email" type="email" required autoComplete="email" className={inputCls}
              value={form.email} onChange={set("email")} />
          </div>
          <div>
            <label htmlFor="password" className={labelCls}>Password (kam az kam 6 characters)</label>
            <input id="password" type="password" required minLength={6} maxLength={64}
              autoComplete="new-password" className={inputCls}
              value={form.password} onChange={set("password")} />
          </div>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label htmlFor="age" className={labelCls}>Umar</label>
              <input id="age" type="number" required min={0} max={120} className={inputCls}
                value={form.age} onChange={set("age")} />
            </div>
            <div>
              <label htmlFor="gender" className={labelCls}>Gender</label>
              <select id="gender" className={inputCls} value={form.gender} onChange={set("gender")}>
                <option value="male">Male</option>
                <option value="female">Female</option>
                <option value="other">Other</option>
              </select>
            </div>
          </div>
          <div>
            <label htmlFor="phone" className={labelCls}>Phone number</label>
            <input id="phone" type="tel" required minLength={7} maxLength={20} className={inputCls}
              value={form.phone} onChange={set("phone")} placeholder="03001234567" />
          </div>

          <Alert type="error">{error}</Alert>

          <button type="submit" disabled={loading} className={`${btnPrimary} w-full`}>
            {loading ? "Account ban raha hai..." : "Register"}
          </button>
        </form>

        <p className="mt-5 text-center text-sm text-slate-600">
          Pehle se account hai?{" "}
          <Link to="/login" className="font-semibold text-teal-700 hover:underline">Login karein</Link>
        </p>
      </div>
    </div>
  );
}

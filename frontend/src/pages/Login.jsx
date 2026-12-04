import { useState } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { useAuth, homeFor } from "../context/AuthContext.jsx";
import Alert from "../components/Alert.jsx";
import { btnPrimary, cardCls, inputCls, labelCls } from "../components/ui.js";

export default function Login() {
  const { user, login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  // Pehle se login ho to seedha apne page par
  if (user) return <Navigate to={homeFor(user.role)} replace />;

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const loggedIn = await login(email.trim(), password);
      const from = location.state?.from?.pathname;
      navigate(from || homeFor(loggedIn.role), { replace: true });
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="mx-auto max-w-md">
      <div className={cardCls}>
        <h1 className="text-xl font-bold">Login</h1>
        <p className="mb-5 mt-1 text-sm text-slate-500">Apne account me daakhil hon.</p>

        {location.state?.from && (
          <div className="mb-4">
            <Alert type="info">Is page ke liye pehle login karein.</Alert>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label htmlFor="email" className={labelCls}>Email</label>
            <input id="email" type="email" required autoComplete="email" className={inputCls}
              value={email} onChange={(e) => setEmail(e.target.value)} placeholder="name@example.com" />
          </div>
          <div>
            <label htmlFor="password" className={labelCls}>Password</label>
            <input id="password" type="password" required autoComplete="current-password" className={inputCls}
              value={password} onChange={(e) => setPassword(e.target.value)} />
          </div>

          <Alert type="error">{error}</Alert>

          <button type="submit" disabled={loading} className={`${btnPrimary} w-full`}>
            {loading ? "Login ho raha hai..." : "Login"}
          </button>
        </form>

        <p className="mt-5 text-center text-sm text-slate-600">
          Naya account chahiye?{" "}
          <Link to="/register" className="font-semibold text-teal-700 hover:underline">Register karein</Link>
        </p>
      </div>
    </div>
  );
}

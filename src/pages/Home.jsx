import { Link } from "react-router-dom";
import { useAuth, homeFor } from "../context/AuthContext.jsx";
import { btnPrimary, btnSecondary, cardCls } from "../components/ui.js";

const features = [
  ["Ghar se booking", "Doctor ki availability aur timing dekh kar online token lein."],
  ["Live queue", "Apni queue position aur estimated waiting time dekhein."],
  ["Smart system", "AI se priority aur waiting time, taake lambi lines kam hon."],
];

export default function Home() {
  const { user } = useAuth();

  return (
    <div className="space-y-10">
      <section className="rounded-2xl bg-gradient-to-br from-teal-600 to-sky-700 px-6 py-14 text-center text-white">
        <h1 className="text-3xl font-bold sm:text-4xl">AI-Based Smart Hospital Queue System</h1>
        <p className="mx-auto mt-3 max-w-xl text-teal-50">
          Lambi line me khade hone ki zaroorat nahi. Doctor dekhein, digital token lein, aur apni
          baari ka intezar ghar se karein.
        </p>
        <div className="mt-6 flex flex-wrap justify-center gap-3">
          <Link to="/doctors" className="rounded-lg bg-white px-5 py-2.5 text-sm font-semibold text-teal-700 hover:bg-teal-50">
            Doctors dekhein
          </Link>
          {user ? (
            <Link to={homeFor(user.role)} className="rounded-lg border border-white/60 px-5 py-2.5 text-sm font-semibold text-white hover:bg-white/10">
              {user.role === "patient" ? "Doctors me jayein" : "Mera panel"}
            </Link>
          ) : (
            <Link to="/register" className="rounded-lg border border-white/60 px-5 py-2.5 text-sm font-semibold text-white hover:bg-white/10">
              Account banayein
            </Link>
          )}
        </div>
      </section>

      <section className="grid gap-4 sm:grid-cols-3">
        {features.map(([title, text]) => (
          <div key={title} className={cardCls}>
            <h3 className="font-semibold text-slate-800">{title}</h3>
            <p className="mt-1 text-sm text-slate-600">{text}</p>
          </div>
        ))}
      </section>

      {!user && (
        <div className="flex justify-center gap-3">
          <Link to="/login" className={btnSecondary}>Login</Link>
          <Link to="/register" className={btnPrimary}>Register</Link>
        </div>
      )}
    </div>
  );
}

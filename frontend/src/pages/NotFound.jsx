import { Link } from "react-router-dom";
import { btnPrimary } from "../components/ui.js";

export default function NotFound() {
  return (
    <div className="py-16 text-center">
      <div className="text-6xl font-extrabold text-slate-300">404</div>
      <p className="mt-2 text-slate-600">Ye page maujood nahi hai.</p>
      <Link to="/" className={`${btnPrimary} mt-5`}>Home par jayein</Link>
    </div>
  );
}

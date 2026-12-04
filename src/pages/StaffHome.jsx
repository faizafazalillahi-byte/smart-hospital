import { useAuth } from "../context/AuthContext.jsx";
import { cardCls } from "../components/ui.js";
import DoctorPanel from "./DoctorPanel.jsx";
import ReceptionPanel from "./ReceptionPanel.jsx";

// Role ke hisab se sahi panel dikhata hai
export default function StaffHome() {
  const { user } = useAuth();

  if (user.role === "doctor") return <DoctorPanel />;
  if (user.role === "reception") return <ReceptionPanel />;

  return (
    <div className="mx-auto max-w-xl">
      <div className={cardCls}>
        <p className="text-sm text-slate-500">Khush amdeed,</p>
        <h1 className="text-2xl font-bold">{user.name}</h1>
        <span className="mt-2 inline-block rounded-full bg-teal-100 px-3 py-1 text-xs font-semibold capitalize text-teal-800">
          {user.role}
        </span>
        <div className="mt-6 rounded-lg border border-dashed border-slate-300 bg-slate-50 p-4">
          <h2 className="font-semibold">Admin Panel</h2>
          <p className="mt-1 text-sm text-slate-600">
            Doctors, timing, rooms aur beds manage karna, aur analytics dekhna.
          </p>
          <p className="mt-3 text-sm font-medium text-amber-700">Ye panel baad ke stage me banega.</p>
        </div>
      </div>
    </div>
  );
}

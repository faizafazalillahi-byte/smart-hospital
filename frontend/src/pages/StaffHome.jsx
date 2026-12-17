import { useAuth } from "../context/AuthContext.jsx";
import DoctorPanel from "./DoctorPanel.jsx";
import ReceptionPanel from "./ReceptionPanel.jsx";
import AdminPanel from "./AdminPanel.jsx";
import PlatformPanel from "./PlatformPanel.jsx";

// The right panel by role: doctor, reception, hospital admin, or platform admin (all hospitals)
export default function StaffHome() {
  const { user } = useAuth();

  if (user.role === "doctor") return <DoctorPanel />;
  if (user.role === "reception") return <ReceptionPanel />;
  if (user.role === "super_admin") return <PlatformPanel />;
  return <AdminPanel />;
}

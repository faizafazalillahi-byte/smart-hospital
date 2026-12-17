import { useAuth } from "../context/AuthContext.jsx";
import DoctorPanel from "./DoctorPanel.jsx";
import ReceptionPanel from "./ReceptionPanel.jsx";
import AdminPanel from "./AdminPanel.jsx";
import PlatformPanel from "./PlatformPanel.jsx";

// Role ke hisaab se sahi panel: doctor, reception, hospital admin, ya platform admin (sab hospitals)
export default function StaffHome() {
  const { user } = useAuth();

  if (user.role === "doctor") return <DoctorPanel />;
  if (user.role === "reception") return <ReceptionPanel />;
  if (user.role === "super_admin") return <PlatformPanel />;
  return <AdminPanel />;
}

import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client.js";
import { useAuth } from "../context/AuthContext.jsx";
import { useLiveEvents } from "../context/LiveContext.jsx";
import Alert from "../components/Alert.jsx";
import Spinner from "../components/Spinner.jsx";
import { btnPrimary, cardCls, inputCls } from "../components/ui.js";
import { groupSchedules, initials } from "../utils/format.js";

export default function Doctors() {
  const { user } = useAuth();
  const [hospitals, setHospitals] = useState([]);
  const [hospitalId, setHospitalId] = useState("");
  const [departments, setDepartments] = useState([]);
  const [doctors, setDoctors] = useState([]);
  const [departmentId, setDepartmentId] = useState("");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [version, setVersion] = useState(0);

  useLiveEvents((ev) => {
    if (ev.event === "doctor") setVersion((v) => v + 1);
  });

  useEffect(() => {
    api.hospitals().then(setHospitals).catch((e) => setError(e.message));
  }, []);

  useEffect(() => {
    setDepartmentId("");
    api.departments(hospitalId || null).then(setDepartments).catch((e) => setError(e.message));
  }, [hospitalId]);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    api
      .doctors(departmentId, hospitalId)
      .then((data) => {
        if (!cancelled) {
          setDoctors(data);
          setError("");
        }
      })
      .catch((e) => !cancelled && setError(e.message))
      .finally(() => !cancelled && setLoading(false));
    return () => {
      cancelled = true;
    };
  }, [departmentId, hospitalId, version]);

  const visible = useMemo(() => {
    const q = search.trim().toLowerCase();
    return q ? doctors.filter((d) => d.name.toLowerCase().includes(q)) : doctors;
  }, [doctors, search]);

  return (
    <div>
      <h1 className="text-2xl font-bold">Doctors</h1>
      <p className="mt-1 text-sm text-slate-500">Choose a hospital, see a doctor's hours and book a token.</p>

      <div className="mt-5 grid gap-3 sm:grid-cols-3">
        <div>
          <label htmlFor="hospital" className="sr-only">Hospital</label>
          <select id="hospital" className={inputCls} value={hospitalId} onChange={(e) => setHospitalId(e.target.value)}>
            <option value="">All hospitals</option>
            {hospitals.map((h) => (
              <option key={h.id} value={h.id}>{h.name}</option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="dept" className="sr-only">Department</label>
          <select id="dept" className={inputCls} value={departmentId} onChange={(e) => setDepartmentId(e.target.value)}>
            <option value="">All departments</option>
            {departments.map((d) => (
              <option key={d.id} value={d.id}>{d.name}</option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="search" className="sr-only">Doctor name</label>
          <input id="search" className={inputCls} placeholder="Search by doctor name"
            value={search} onChange={(e) => setSearch(e.target.value)} />
        </div>
      </div>

      <div className="mt-5">
        <Alert type="error">{error}</Alert>
      </div>

      {loading && doctors.length === 0 ? (
        <Spinner />
      ) : visible.length === 0 && !error ? (
        <div className={`${cardCls} mt-5 text-center text-slate-500`}>No doctors found.</div>
      ) : (
        <div className="mt-5 grid gap-4 sm:grid-cols-2">
          {visible.map((doc) => {
            const timings = groupSchedules(doc.schedules);
            return (
              <div key={doc.id} className={cardCls} data-testid="doctor-card">
                <div className="flex items-start gap-3">
                  <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-full bg-teal-100 font-bold text-teal-700">
                    {initials(doc.name)}
                  </div>
                  <div className="min-w-0 flex-1">
                    <h2 className="truncate font-semibold text-slate-900">{doc.name}</h2>
                    <p className="text-sm text-slate-500">{doc.department_name}{doc.specialization ? ` · ${doc.specialization}` : ""}</p>
                    {doc.hospital_name && <p className="text-sm font-medium text-teal-700" data-testid="doctor-hospital">{doc.hospital_name}</p>}
                  </div>
                  <span className={`rounded-full px-2.5 py-1 text-xs font-semibold ${
                    doc.is_available ? "bg-green-100 text-green-800" : "bg-red-100 text-red-700"
                  }`}>
                    {doc.is_available ? "Available" : "Not available"}
                  </span>
                </div>

                <div className="mt-4 text-sm">
                  <div className="font-medium text-slate-700">Hours</div>
                  {timings.length === 0 ? (
                    <p className="text-slate-500">Hours have not been set yet.</p>
                  ) : (
                    <ul className="mt-1 space-y-0.5 text-slate-600">
                      {timings.map((t) => (
                        <li key={t.time}>{t.days}: {t.time}</li>
                      ))}
                    </ul>
                  )}
                  {doc.room_name && <p className="mt-2 text-slate-600">Room: {doc.room_name}</p>}
                  <p className="mt-2 text-slate-500">About {doc.avg_consult_minutes} minutes per patient</p>
                </div>

                {(!user || user.role === "patient") && (
                  <div className="mt-4">
                    {doc.is_available && timings.length > 0 ? (
                      <Link to={`/book/${doc.id}`} className={`${btnPrimary} w-full`}>Book a token</Link>
                    ) : (
                      <button disabled className={`${btnPrimary} w-full`}>Booking closed</button>
                    )}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

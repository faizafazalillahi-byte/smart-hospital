// Backend se baat karne ka ek hi jagah. Har page isi file ke functions use karta hai.
const BASE_URL = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

// WebSocket ka address (http -> ws)
export const WS_URL = BASE_URL.replace(/^http/, "ws") + "/ws/queue";

const TOKEN_KEY = "sh_token";
export const getToken = () => localStorage.getItem(TOKEN_KEY);
export const setToken = (token) => localStorage.setItem(TOKEN_KEY, token);
export const clearToken = () => localStorage.removeItem(TOKEN_KEY);

// Token expire ho jaye to AuthContext logout kar de (neeche set hota hai)
let onUnauthorized = null;
export const setUnauthorizedHandler = (fn) => {
  onUnauthorized = fn;
};

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

// FastAPI errors ko seedhi insani zubaan me badalta hai
function errorMessage(data, status) {
  const detail = data && data.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail
      .map((e) => `${(e.loc || []).slice(1).join(".")}: ${e.msg}`)
      .join(", ");
  }
  return `Server error (${status})`;
}

async function request(path, { method = "GET", body, form, auth = true } = {}) {
  const headers = {};
  const token = getToken();
  if (auth && token) headers.Authorization = `Bearer ${token}`;

  let payload;
  if (form) {
    headers["Content-Type"] = "application/x-www-form-urlencoded";
    payload = new URLSearchParams(form);
  } else if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    payload = JSON.stringify(body);
  }

  let res;
  try {
    res = await fetch(BASE_URL + path, { method, headers, body: payload });
  } catch {
    throw new ApiError(
      "Cannot connect to the server. Is the backend running? (uvicorn app.main:app --reload)",
      0
    );
  }

  if (res.status === 204) return null;

  let data = null;
  try {
    data = await res.json();
  } catch {
    /* khali jawab */
  }

  if (!res.ok) {
    if (res.status === 401 && auth && token && onUnauthorized) onUnauthorized();
    throw new ApiError(errorMessage(data, res.status), res.status);
  }
  return data;
}

export const api = {
  // Platform admin (super_admin): saare hospitals
  platform: {
    hospitals: () => request("/hospitals/manage"),
    overview: () => request("/hospitals/overview"),
    create: (body) => request("/hospitals", { method: "POST", body }),
    update: (id, body) => request(`/hospitals/${id}`, { method: "PATCH", body }),
    addAdmin: (id, body) => request(`/hospitals/${id}/admins`, { method: "POST", body }),
  },
  // Auth
  login: (email, password) =>
    request("/auth/login", { method: "POST", form: { username: email, password }, auth: false }),
  register: (data) => request("/auth/register", { method: "POST", body: data, auth: false }),
  me: () => request("/auth/me"),

  // Public
  departments: (hospitalId) =>
    request(hospitalId ? `/departments?hospital_id=${hospitalId}` : "/departments", { auth: false }),
  hospitals: () => request("/hospitals", { auth: false }),
  notifications: () => request("/notifications"),
  patientProfile: () => request("/patients/me"),
  updatePatientProfile: (body) => request("/patients/me", { method: "PATCH", body }),
  downloadCsv: async (days = 7) => {
    const res = await fetch(`${BASE_URL}/analytics/export.csv?days=${days}`, {
      headers: { Authorization: `Bearer ${getToken()}` },
    });
    if (!res.ok) throw new ApiError("Could not download the report.", res.status);
    const url = URL.createObjectURL(await res.blob());
    const link = document.createElement("a");
    link.href = url;
    link.download = `tokens-last-${days}-days.csv`;
    link.click();
    URL.revokeObjectURL(url);
  },
  unreadCount: () => request("/notifications/unread-count"),
  readAll: () => request("/notifications/read-all", { method: "POST" }),
  reportLate: (appointmentId, minutes) => request(`/queue/${appointmentId}/late`, { method: "POST", body: { minutes } }),
  giveFeedback: (body) => request("/feedback", { method: "POST", body }),
  feedbackSummary: () => request("/feedback/summary"),
  postNotice: (doctorId, kind, message) => request(`/doctors/${doctorId}/notice`, { method: "POST", body: { kind, message } }),
  clearNotice: (doctorId) => request(`/doctors/${doctorId}/notice`, { method: "DELETE" }),
  doctors: (departmentId, hospitalId) => {
    const q = new URLSearchParams();
    if (departmentId) q.set("department_id", departmentId);
    if (hospitalId) q.set("hospital_id", hospitalId);
    const qs = q.toString();
    return request(qs ? `/doctors?${qs}` : "/doctors", { auth: false });
  },
  doctor: (id) => request(`/doctors/${id}`, { auth: false }),
  slots: (id, date) => request(`/doctors/${id}/slots?date=${date}`, { auth: false }),

  // Patient
  bookAppointment: (doctor_id, appointment_date) =>
    request("/appointments", { method: "POST", body: { doctor_id, appointment_date } }),
  myAppointments: () => request("/appointments/my"),
  cancelAppointment: (id) => request(`/appointments/${id}/cancel`, { method: "POST" }),
  myQueueStatus: () => request("/queue/my-status"),

  // Doctor
  myDoctorProfile: () => request("/doctors/me/profile"),
  setAvailability: (id, is_available) =>
    request(`/doctors/${id}/availability`, { method: "PATCH", body: { is_available } }),
  myQueue: () => request("/queue/today"),
  callNext: () => request("/queue/call-next", { method: "POST" }),
  completeConsultation: (id) => request(`/queue/${id}/complete`, { method: "POST" }),
  markNoShow: (id) => request(`/queue/${id}/no-show`, { method: "POST" }),

  // Triage (reception / doctor)
  triageSymptoms: () => request("/triage/symptoms", { auth: false }),
  runTriage: (data) => request("/triage", { method: "POST", body: data }),
  overrideTriage: (appointmentId, priority, reason) =>
    request(`/triage/${appointmentId}/override`, { method: "POST", body: { priority, reason } }),

  // Admin: analytics, rooms/beds, doctors, users
  analytics: (days = 7) => request(`/analytics/overview?days=${days}`),
  resources: () => request("/resources"),
  createResource: (name, type) => request("/resources", { method: "POST", body: { name, type } }),
  updateResource: (id, body) => request(`/resources/${id}`, { method: "PATCH", body }),
  deleteResource: (id) => request(`/resources/${id}`, { method: "DELETE" }),
  assignBed: (id, appointment_id) =>
    request(`/resources/${id}/assign`, { method: "POST", body: { appointment_id } }),
  releaseBed: (id) => request(`/resources/${id}/release`, { method: "POST" }),
  addSchedule: (doctorId, body) => request(`/doctors/${doctorId}/schedules`, { method: "POST", body }),
  deleteSchedule: (scheduleId) => request(`/doctors/schedules/${scheduleId}`, { method: "DELETE" }),
  updateDoctor: (id, body) => request(`/doctors/${id}`, { method: "PATCH", body }),
  createDoctorAccount: (body) => request("/admin/doctors", { method: "POST", body }),
  users: () => request("/admin/users"),
  createStaff: (body) => request("/admin/users", { method: "POST", body }),
  createDepartment: (name) => request("/departments", { method: "POST", body: { name } }),

  // Reception
  suggestDoctor: (departmentId) =>
    request(departmentId ? `/queue/suggest-doctor?department_id=${departmentId}` : "/queue/suggest-doctor"),
  todayAppointments: () => request("/appointments"),
  appointmentsOn: (day) => request(`/appointments?date=${day}`),
  adminPatients: () => request("/admin/patients"),
  walkIn: (data) => request("/appointments/walkin", { method: "POST", body: data }),
  doctorQueueEntries: (doctorId) => request(`/queue/doctor/${doctorId}/entries`),
  doctorQueueSummary: (doctorId) => request(`/queue/doctor/${doctorId}`, { auth: false }),
};

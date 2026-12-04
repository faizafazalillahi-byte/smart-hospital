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
      "Server se connection nahi ho raha. Kya backend chal raha hai? (uvicorn app.main:app --reload)",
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
  // Auth
  login: (email, password) =>
    request("/auth/login", { method: "POST", form: { username: email, password }, auth: false }),
  register: (data) => request("/auth/register", { method: "POST", body: data, auth: false }),
  me: () => request("/auth/me"),

  // Public
  departments: () => request("/departments", { auth: false }),
  doctors: (departmentId) =>
    request(departmentId ? `/doctors?department_id=${departmentId}` : "/doctors", { auth: false }),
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

  // Reception
  walkIn: (data) => request("/appointments/walkin", { method: "POST", body: data }),
  doctorQueueEntries: (doctorId) => request(`/queue/doctor/${doctorId}/entries`),
  doctorQueueSummary: (doctorId) => request(`/queue/doctor/${doctorId}`, { auth: false }),
};

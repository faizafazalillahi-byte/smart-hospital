export const DAY_SHORT = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

const pad = (n) => String(n).padStart(2, "0");

// "2026-10-28" (the local date on your laptop, not UTC)
export function toDateStr(d) {
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}
export const todayStr = () => toDateStr(new Date());
export function addDaysStr(days) {
  const d = new Date();
  d.setDate(d.getDate() + days);
  return toDateStr(d);
}

export function formatDate(str) {
  const [y, m, d] = str.split("-").map(Number);
  return new Date(y, m - 1, d).toLocaleDateString("en-GB", {
    weekday: "short",
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}

export function relativeDay(str) {
  if (str === todayStr()) return "Today";
  if (str === addDaysStr(1)) return "Tomorrow";
  return null;
}

// "09:00:00" -> "09:00"
export const formatTime = (t) => t.slice(0, 5);

// [0,1,2,3,4,5] -> "Mon–Sat"
export function formatDays(days) {
  const sorted = [...new Set(days)].sort((a, b) => a - b);
  const parts = [];
  let i = 0;
  while (i < sorted.length) {
    let j = i;
    while (j + 1 < sorted.length && sorted[j + 1] === sorted[j] + 1) j++;
    if (j - i + 1 >= 3) {
      parts.push(`${DAY_SHORT[sorted[i]]}–${DAY_SHORT[sorted[j]]}`);
    } else {
      for (let k = i; k <= j; k++) parts.push(DAY_SHORT[sorted[k]]);
    }
    i = j + 1;
  }
  return parts.join(", ");
}

// Days with the same hours are shown on one line: [{days:"Mon–Sat", time:"09:00 – 21:00"}]
export function groupSchedules(schedules) {
  const map = new Map();
  for (const s of schedules) {
    const time = `${formatTime(s.start_time)} – ${formatTime(s.end_time)}`;
    if (!map.has(time)) map.set(time, []);
    map.get(time).push(s.day_of_week);
  }
  return [...map.entries()].map(([time, days]) => ({ time, days: formatDays(days) }));
}

export function initials(name) {
  return name
    .replace(/^Dr\.?\s*/i, "")
    .split(" ")
    .filter(Boolean)
    .slice(0, 2)
    .map((w) => w[0].toUpperCase())
    .join("");
}

// "~22 min (15–31)": AI range ho to saath dikhayein
export function waitLabel(e) {
  if (e.est_wait_minutes == null) return "-";
  const range = e.est_low != null && e.est_high != null ? ` (${e.est_low}–${e.est_high})` : "";
  return `~${e.est_wait_minutes} min${range}`;
}

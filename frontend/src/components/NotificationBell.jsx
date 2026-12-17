import { useEffect, useState } from "react";
import { api } from "../api/client.js";
import { useLiveEvents } from "../context/LiveContext.jsx";

// Navbar ki bell: naye notifications ka count, aur click par list.
// Patient ko apni, staff ko apne hospital ki notifications dikhti hain.
export default function NotificationBell() {
  const [open, setOpen] = useState(false);
  const [items, setItems] = useState([]);
  const [unread, setUnread] = useState(0);

  async function refresh() {
    try {
      const [count, list] = await Promise.all([api.unreadCount(), api.notifications()]);
      setUnread(count.unread);
      setItems(list);
    } catch {
      /* network ka masla: agli dafa dobara */
    }
  }

  useEffect(() => {
    refresh();
    const timer = setInterval(refresh, 10000);
    return () => clearInterval(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useLiveEvents(() => refresh());

  async function readAll() {
    await api.readAll();
    refresh();
  }

  return (
    <div className="relative">
      <button type="button" aria-label="Notifications" onClick={() => setOpen(!open)}
        className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50">
        Notifications
        {unread > 0 && (
          <span data-testid="unread-badge" className="ml-2 rounded-full bg-red-600 px-2 py-0.5 text-xs font-bold text-white">
            {unread}
          </span>
        )}
      </button>
      {open && (
        <div className="absolute right-0 z-20 mt-2 w-80 max-w-[90vw] rounded-xl border border-slate-200 bg-white p-3 shadow-lg"
          data-testid="notification-list">
          <div className="flex items-center justify-between pb-2">
            <span className="font-semibold">Notifications</span>
            {unread > 0 && (
              <button type="button" onClick={readAll} className="text-xs font-semibold text-teal-700 underline">Mark all read</button>
            )}
          </div>
          {items.length === 0 ? (
            <p className="py-4 text-center text-sm text-slate-500">No notifications yet.</p>
          ) : (
            <ul className="max-h-96 divide-y divide-slate-100 overflow-y-auto">
              {items.map((n) => (
                <li key={n.id} className={`py-2 text-sm ${n.read ? "text-slate-500" : "font-semibold text-slate-800"}`}>
                  <div>{n.message}</div>
                  <div className="mt-0.5 text-xs font-normal text-slate-400">
                    {new Date(n.created_at + "Z").toLocaleString()} · {n.kind.replace(/_/g, " ")}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}

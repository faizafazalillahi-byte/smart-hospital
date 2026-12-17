import { useState } from "react";
import NotificationBell from "./NotificationBell.jsx";
import { Link, NavLink, useNavigate } from "react-router-dom";
import { useAuth, homeFor } from "../context/AuthContext.jsx";

const linkCls = ({ isActive }) =>
  `rounded-md px-3 py-2 text-sm font-medium ${
    isActive ? "bg-teal-50 text-teal-700" : "text-slate-600 hover:bg-slate-100"
  }`;

export default function Navbar() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);

  function handleLogout() {
    logout();
    setOpen(false);
    navigate("/");
  }

  const close = () => setOpen(false);

  return (
    <header className="sticky top-0 z-10 border-b border-slate-200 bg-white">
      <div className="mx-auto flex max-w-5xl items-center justify-between px-4 py-3">
        <Link to="/" onClick={close} className="flex items-center gap-2 text-lg font-bold text-teal-700">
          <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-teal-600 text-white">+</span>
          Smart Hospital
        </Link>

        <button
          type="button"
          aria-label={open ? "Close menu" : "Open menu"}
          aria-expanded={open}
          onClick={() => setOpen(!open)}
          className="rounded-md border border-slate-300 px-3 py-1.5 text-sm md:hidden"
        >
          {open ? "Close" : "Menu"}
        </button>

        <nav
          className={`${open ? "flex" : "hidden"} absolute left-0 top-full w-full flex-col gap-1 border-b border-slate-200 bg-white p-3 md:static md:flex md:w-auto md:flex-row md:items-center md:border-0 md:p-0`}
        >
          <NavLink to="/doctors" onClick={close} className={linkCls}>
            Doctors
          </NavLink>
          {user?.role === "patient" && (
            <>
              <NavLink to="/profile" onClick={close} className={linkCls}>
                Profile
              </NavLink>
              <NavLink to="/live" onClick={close} className={linkCls}>
                Live Queue
              </NavLink>
              <NavLink to="/my-appointments" onClick={close} className={linkCls}>
                My Tokens
              </NavLink>
            </>
          )}
          {user && user.role !== "patient" && (
            <NavLink to={homeFor(user.role)} onClick={close} className={linkCls}>
              My Panel
            </NavLink>
          )}

          {user ? (
            <div className="mt-2 flex items-center gap-3 border-t border-slate-100 pt-3 md:mt-0 md:ml-3 md:border-0 md:pt-0">
              <NotificationBell />
              <div className="text-sm leading-tight">
                <div className="font-semibold text-slate-800">{user.name}</div>
                <div className="text-xs capitalize text-slate-500">{user.role.replace("_", " ")}{user.hospital_name ? ` · ${user.hospital_name}` : ""}</div>
              </div>
              <button
                type="button"
                onClick={handleLogout}
                className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
              >
                Logout
              </button>
            </div>
          ) : (
            <div className="mt-2 flex items-center gap-2 border-t border-slate-100 pt-3 md:mt-0 md:ml-3 md:border-0 md:pt-0">
              <Link
                to="/login"
                onClick={close}
                className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
              >
                Login
              </Link>
              <Link
                to="/register"
                onClick={close}
                className="rounded-lg bg-teal-600 px-3 py-1.5 text-sm font-semibold text-white hover:bg-teal-700"
              >
                Register
              </Link>
            </div>
          )}
        </nav>
      </div>
    </header>
  );
}

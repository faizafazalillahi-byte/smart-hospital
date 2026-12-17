import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api, clearToken, getToken, setToken, setUnauthorizedHandler } from "../api/client.js";

const AuthContext = createContext(null);
const USER_KEY = "sh_user";

function readStoredUser() {
  try {
    return JSON.parse(localStorage.getItem(USER_KEY));
  } catch {
    return null;
  }
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => (getToken() ? readStoredUser() : null));
  const [ready, setReady] = useState(false);

  const logout = useCallback(() => {
    clearToken();
    localStorage.removeItem(USER_KEY);
    setUser(null);
  }, []);

  // Token expire ho to khud logout
  useEffect(() => {
    setUnauthorizedHandler(logout);
  }, [logout]);

  // Page khulte hi check karein ke saved token abhi bhi sahi hai
  useEffect(() => {
    if (!getToken()) {
      setReady(true);
      return;
    }
    api
      .me()
      .then((me) => {
        const fresh = { name: me.name, role: me.role, email: me.email, hospital_id: me.hospital_id, hospital_name: me.hospital_name };
        localStorage.setItem(USER_KEY, JSON.stringify(fresh));
        setUser(fresh);
      })
      .catch(() => {
        /* 401 par logout khud ho jata hai; server band ho to saved user rehne dein */
      })
      .finally(() => setReady(true));
  }, []);

  async function refresh() {
    const me = await api.me();
    const fresh = { name: me.name, role: me.role, email: me.email, hospital_id: me.hospital_id, hospital_name: me.hospital_name };
    localStorage.setItem(USER_KEY, JSON.stringify(fresh));
    setUser(fresh);
  }

  async function login(email, password) {
    const data = await api.login(email, password);
    setToken(data.access_token);
    const loggedIn = { name: data.name, role: data.role, email, hospital_id: data.hospital_id, hospital_name: data.hospital_name };
    localStorage.setItem(USER_KEY, JSON.stringify(loggedIn));
    setUser(loggedIn);
    return loggedIn;
  }

  return (
    <AuthContext.Provider value={{ user, ready, login, logout, refresh }}>{children}</AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}

// Role ke hisab se login ke baad kahan jana hai
export function homeFor(role) {
  return role === "patient" ? "/doctors" : "/staff";
}

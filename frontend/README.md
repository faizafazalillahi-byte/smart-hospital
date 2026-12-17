# Frontend (React + Vite)

The website for patients, reception, doctors and admins.

## Run

    npm install       (once, after setup.bat it is already done)
    npm run dev       (starts the site at http://localhost:5173)

The backend must be running at `http://127.0.0.1:8000` (see `run_backend.bat` in the main folder).
The CORS setting in the backend allows only `http://localhost:5173`, so use exactly this address.

## Build

    npm run build     (creates the `dist` folder for a production build)

## Structure

| Folder | Contents |
|---|---|
| `src/pages` | One file per page (login, doctors, booking, live queue, doctor panel, reception, admin, platform admin, profile) |
| `src/components` | Shared pieces: navbar, notification bell, triage form, bed board, charts, alerts |
| `src/api` | `client.js`: every call to the backend API is in this one file |
| `src/context` | `AuthContext` (login state and JWT), `LiveContext` (WebSocket connection) |
| `src/hooks` | `usePolling` (refreshes data every few seconds) |
| `src/utils` | Date and time formatting helpers |

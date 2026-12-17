import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  // Port 5173 is fixed because the backend CORS allows only this port
  server: { port: 5173, strictPort: true },
});

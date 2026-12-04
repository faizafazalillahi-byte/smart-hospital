import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  // Port 5173 fix hai, kyunke backend ke CORS me yehi port allowed hai
  server: { port: 5173, strictPort: true },
});

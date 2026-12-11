import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// En dev, l'interface tourne sur 5180 et appelle l'API de la tour sur 8010.
export default defineConfig({
  base: "./", // chemins relatifs, pour être servie sous /tower
  plugins: [react()],
  server: { port: 5180, proxy: { "/api": "http://localhost:8010" } },
});

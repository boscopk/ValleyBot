import { defineConfig } from "vite";
import react from "@vitejs/plugin-react-swc";
import path from "path";

// https://vitejs.dev/config/
export default defineConfig({
  server: {
    host: "::",
    // Default do Vite. 8080 colide com a porta de debug remoto do CEF da
    // Steam em muitas instalações (abre "localhost:8080" com a UI da Steam
    // em vez do app) — evite voltar pra 8080.
    port: 5173,
  },
  plugins: [react()],
  resolve: {
    alias: {
      "@": path.resolve(__dirname, "./src"),
    },
  },
  // Sem manualChunks: a divisão manual criava um ciclo de import entre o
  // chunk do React e o chunk "catch-all" (um importava do outro) — só
  // aparecia no build de produção (vite build), nunca no `npm run dev`, e
  // quebrava com "Cannot read properties of undefined (reading 'forwardRef')"
  // dependendo da ordem de avaliação dos módulos no navegador. O chunking
  // automático do Rollup evita esse tipo de ciclo.
});

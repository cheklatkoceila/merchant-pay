import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// En développement, les appels /api sont redirigés vers l'API FastAPI (port 8000)
export default defineConfig({
  plugins: [react()],
  build: { chunkSizeWarningLimit: 1000 }, // graphiques (Recharts) dans le paquet principal, l'espace admin et la carte à part
  server: { port: 5173, proxy: { '/api': 'http://localhost:8000', '/media': 'http://localhost:8000' } },
  preview: { proxy: { '/api': 'http://localhost:8000', '/media': 'http://localhost:8000' } },
})

import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import path from 'path';

export default defineConfig({
  plugins: [react()],
  root: 'frontend',
  base: './',
  resolve: {
    alias: { '@': path.resolve(__dirname, 'frontend/src') }
  },
  server: { port: 5173, strictPort: true },
  build: {
    outDir: '../frontend/dist',
    emptyOutDir: true
  }
});

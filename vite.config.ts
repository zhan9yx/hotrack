import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// Use relative base './' so static builds work identically on GitHub Pages (/hotrack/),
// Tencent EdgeOne Pages, Cloudflare Pages, custom domains, and local preview.
export default defineConfig({
  base: './',
  plugins: [react()],
  build: {
    target: 'esnext',
    outDir: 'dist',
    assetsDir: 'assets',
  },
});

import { defineConfig } from 'vitest/config';
import react from '@vitejs/plugin-react';

const backendPort = process.env.MONITORING_PORT || '8091';
export default defineConfig({
  plugins: [react()],
  server: { host: '127.0.0.1', port: 5173, strictPort: true,
    proxy: { '/api': `http://127.0.0.1:${backendPort}` } },
  test: { environment: 'jsdom', setupFiles: ['./src/test-setup.ts'] },
});

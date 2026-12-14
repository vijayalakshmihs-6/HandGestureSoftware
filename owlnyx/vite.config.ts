import { defineConfig } from 'vitest/config';
import react from '@vitejs/plugin-react';
import path from 'node:path';

export default defineConfig({
  plugins: [react()],
  resolve: { alias: { '@': path.resolve(import.meta.dirname, 'src') } },
  // The charting library is the one large dependency. It loads only with the Performance page, which is
  // imported lazily, so its chunk is allowed to be bigger than the default warning size.
  build: { chunkSizeWarningLimit: 700 },
  test: { globals: true, environment: 'jsdom', setupFiles: './src/test/setup.ts', testTimeout: 15000 },
});

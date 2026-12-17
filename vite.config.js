import { defineConfig } from 'vite';

export default defineConfig({
  server: {
    proxy: {
      '/snapshot': 'http://127.0.0.1:8000',
      '/events': 'http://127.0.0.1:8000',
      '/advance': 'http://127.0.0.1:8000',
    },
  },
});

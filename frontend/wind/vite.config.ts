import { defineConfig } from 'vite';

const upstream = 'http://127.0.0.1:8000';
const previewOrigin = 'http://127.0.0.1:5173';

// Before Vite's /api proxy: translate only requests from the local frontend's own origin.
// Untrusted browser origins are left unchanged so Python's existing cross-origin-write
// rejection remains effective.
const trustLocalOrigin = (server: { middlewares: { use: (fn: (request: { url?: string; headers: { origin?: string } }, response: unknown, next: () => void) => void) => void } }) => {
  server.middlewares.use((request, _response, next) => {
    if (request.url?.startsWith('/api/') && request.headers.origin === previewOrigin) {
      request.headers.origin = upstream;
    }
    next();
  });
};

export default defineConfig({
  plugins: [{
    name: 'taskafdy-trusted-dev-origin',
    configureServer: trustLocalOrigin,
    configurePreviewServer: trustLocalOrigin, // production-build verification (`vite preview`)
  }],
  build: {
    // The canvas chunk (Apollo React canvas, ~2 MB) is loaded on demand by Process Studio and Workflow Builder only;
    // scripts/check-bundle-budget.mjs enforces explicit budgets instead of the generic 500 kB warning.
    chunkSizeWarningLimit: 2500,
    rollupOptions: {
      output: {
        // Stable vendor chunk: React rarely changes, so it stays cached across application releases.
        manualChunks(id) {
          if (/node_modules\/(react|react-dom|scheduler)\//.test(id)) return 'react-vendor';
          return undefined;
        },
      },
    },
  },
  base: '/',
  server: {
    host: '127.0.0.1',
    port: 5173,
    strictPort: true,
    proxy: { '/api': { target: upstream, changeOrigin: true } },
  },
  preview: {host:'127.0.0.1',port:5173,proxy:{'/api':{target:upstream,changeOrigin:true}}},
});

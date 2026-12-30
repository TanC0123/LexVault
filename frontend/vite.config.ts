import path from 'node:path';
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';

const javaTarget = process.env.VITE_JAVA_API_TARGET || 'http://127.0.0.1:8080';
const aiTarget = process.env.VITE_AI_API_TARGET || 'http://127.0.0.1:8000';

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: {
      '@': path.resolve(__dirname, './src'),
    },
  },
  build: {
    outDir: process.env.VITE_OUT_DIR || 'dist',
    rollupOptions: {
      output: {
        manualChunks: {
          echarts: ['echarts'],
          xyflow: ['@xyflow/react'],
          vendor: ['react', 'react-dom', 'lucide-react'],
        },
      },
    },
  },
  server: {
    host: '0.0.0.0',
    port: Number(process.env.FRONTEND_PORT || 5173),
    strictPort: true,
    proxy: {
      '/api/v1/ai': {
        target: aiTarget,
        changeOrigin: true,
      },
      '/api/v1': {
        target: javaTarget,
        changeOrigin: true,
      },
    },
  },
  preview: {
    host: '0.0.0.0',
    port: Number(process.env.FRONTEND_PORT || 5173),
    strictPort: true,
    proxy: {
      '/api/v1/ai': {
        target: aiTarget,
        changeOrigin: true,
      },
      '/api/v1': {
        target: javaTarget,
        changeOrigin: true,
      },
    },
  },
});

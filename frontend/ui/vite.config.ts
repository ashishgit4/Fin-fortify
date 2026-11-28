import { defineConfig } from 'vite';
import { resolve } from 'node:path';
import tailwindcss from '@tailwindcss/vite';

export default defineConfig({
  plugins: [tailwindcss()],
  define: { 'process.env.NODE_ENV': JSON.stringify('production') },
  resolve: { alias: { '@': resolve(__dirname, 'src') } },
  build: {
    outDir: '../vendor/skiper39',
    emptyOutDir: false,
    lib: {
      entry: resolve(__dirname, 'src/main.tsx'),
      name: 'FinFortifyFooter',
      formats: ['iife'],
      fileName: () => 'footer.js'
    }
  }
});

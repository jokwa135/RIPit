import { defineConfig } from 'vite'
import { fileURLToPath } from 'node:url'
import { resolve } from 'node:path'

const root = fileURLToPath(new URL('.', import.meta.url))
const libraries = resolve(root, 'vendor/libraries-dev')

export default defineConfig({
  root,
  base: './',
  publicDir: false,
  resolve: {
    alias: [{ find: /^libraries\/([\w-]+)$/, replacement: libraries + '/packages/$1/src/index.ts' }],
    dedupe: ['react', 'react-dom', '@paper-design/shaders'],
  },
  esbuild: { jsx: 'automatic' },
  build: {
    target: 'es2022',
    outDir: 'dist',
    emptyOutDir: true,
    rollupOptions: {
      input: { index: resolve(root, 'index.html') },
      output: {
        entryFileNames: 'assets/[name].js',
        chunkFileNames: 'assets/[name].js',
        assetFileNames: 'assets/[name][extname]',
      },
    },
  },
})

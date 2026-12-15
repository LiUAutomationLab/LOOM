import { defineConfig } from 'vite';
// `npm run build:page`: the web page with models to turn, as plain files for any web host. Relative links, so it works in a subfolder.
export default defineConfig({ root: import.meta.dirname, base: './', build: { outDir: '../dist-page', emptyOutDir: true, target: 'es2022', assetsInlineLimit: 0 } });

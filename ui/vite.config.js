import { defineConfig } from "vite";
export default defineConfig({
  build: {
    outDir: "../src/course_kit/studio",
    emptyOutDir: false,
    rollupOptions: {
      input: "main.tsx",
      output: { entryFileNames: "studio.js", assetFileNames: "studio.[ext]" },
    },
  },
});

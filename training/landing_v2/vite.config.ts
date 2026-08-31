import path from "node:path";
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  // Người nhận bản zip hoặc image Docker không biết mình đang cầm ảnh chụp
  // lúc nào. Ngày dựng đóng vào chân trang để mọi bản đều tự khai.
  define: {
    __BUILD_DATE__: JSON.stringify(new Date().toISOString().slice(0, 10)),
  },
  resolve: {
    alias: { "@": path.resolve(import.meta.dirname, "./src") },
  },
  build: { outDir: "dist", sourcemap: false },
});

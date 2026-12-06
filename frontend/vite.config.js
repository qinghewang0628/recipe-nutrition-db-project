import { defineConfig } from "vite";
export default defineConfig({
  base: "/ui/",
  server: {
    host: "127.0.0.1",
    port: 5173,
    proxy: {
      "/api": {
        target: "http://127.0.0.1:8503",
        rewrite: (path) => path.replace(/^\/api/, ""),
      },
    },
  },
});

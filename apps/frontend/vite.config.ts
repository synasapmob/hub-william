import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { defineConfig, loadEnv, type Plugin } from "vite";
import { reactRouter } from "@react-router/dev/vite";
import tailwindcss from "@tailwindcss/vite";

import { catalogEndpoint } from "./scripts/vite/catalog-endpoint.ts";
import { siteFiles } from "./scripts/vite/site-files.ts";

const INSTALL_SCRIPT_PATH = fileURLToPath(
  new URL("../api/src/api/gateway/install/gateway.sh", import.meta.url),
);

/** Where the site names the gateway installer, which the API serves at /gateway.sh. */
const INSTALL_SCRIPT_ADDRESS = "/tools/@default/gateway.sh";

function localInstallScriptPlugin(devApiTarget?: string): Plugin {
  const serveLocalInstallScript = (
    req: { url?: string },
    res: {
      statusCode: number;
      setHeader: (name: string, value: string) => void;
      end: (body: string) => void;
    },
    next: () => void,
  ) => {
    if (req.url?.split("?")[0] !== INSTALL_SCRIPT_ADDRESS) {
      next();
      return;
    }
    const baseUrl = (
      process.env.VITE_API_BASE_URL ?? "http://localhost:8080"
    ).replace(/\/$/, "");
    const script = readFileSync(INSTALL_SCRIPT_PATH, "utf8").replace(
      "__HUB_WILLIAM_BASE_URL__",
      baseUrl,
    );
    res.statusCode = 200;
    res.setHeader("Content-Type", "text/plain; charset=utf-8");
    res.setHeader("Cache-Control", "no-store");
    res.end(script);
  };

  return {
    name: "hub-william-local-install-script",
    configureServer(server) {
      if (!devApiTarget) {
        server.middlewares.use(serveLocalInstallScript);
      }
    },
    configurePreviewServer(server) {
      if (!devApiTarget) {
        server.middlewares.use(serveLocalInstallScript);
      }
    },
  };
}

// https://vite.dev/config/
export default defineConfig(({ mode }) => {
  const devApiTarget = loadEnv(
    mode,
    fileURLToPath(new URL(".", import.meta.url)),
    "DEV_",
  ).DEV_API_PROXY_TARGET;

  return {
    // The path the site is served under; `/` unless a host serves it from a
    // sub-path. It has to match `basename` in react-router.config.ts, or the
    // router and the asset URLs disagree about where the site lives.
    base: process.env.VITE_BASE_PATH ?? "/",
    plugins: [
      tailwindcss(),
      reactRouter(),
      catalogEndpoint(),
      siteFiles(),
      localInstallScriptPlugin(devApiTarget),
    ],
    server: {
      host: "127.0.0.1",
      proxy: devApiTarget
        ? {
            [INSTALL_SCRIPT_ADDRESS]: {
              target: devApiTarget,
              changeOrigin: true,
              rewrite: () => "/gateway.sh",
            },
            "/api": {
              target: devApiTarget,
              changeOrigin: true,
              configure(proxy) {
                proxy.on("proxyReq", (proxyRequest, request) => {
                  // Only translate our own dev origin; preserve foreign origins.
                  if (
                    request.headers.origin === `http://${request.headers.host}`
                  )
                    proxyRequest.setHeader(
                      "origin",
                      new URL(devApiTarget).origin,
                    );
                });
              },
            },
          }
        : undefined,
    },
    preview: {
      host: "127.0.0.1",
    },
    resolve: {
      alias: {
        "@": new URL("./src", import.meta.url).pathname,
      },
    },
  };
});

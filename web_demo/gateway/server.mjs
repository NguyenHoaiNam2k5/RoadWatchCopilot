import express from "express";
import httpProxy from "http-proxy";
import http from "node:http";
import path from "node:path";
import { fileURLToPath } from "node:url";

const port = Number.parseInt(process.env.PORT || "8080", 10);
const maxUploadBytes = Number.parseInt(process.env.ROADWATCH_MAX_UPLOAD_MB || "25", 10) * 1_048_576;
const driverIds = ["driver-1", "driver-2", "driver-3"];
const origins = new Map(driverIds
  .map((driverId, index) => [driverId, process.env[`ROADWATCH_DRIVER_${index + 1}_ORIGIN`]])
  .filter(([, origin]) => typeof origin === "string" && /^https?:\/\//.test(origin)));

if (!origins.has("driver-1")) throw new Error("ROADWATCH_DRIVER_1_ORIGIN must be an http(s) origin");

function driverFor(request) {
  const parsed = new URL(request.url || "/", "http://gateway.local");
  const candidate = request.headers["x-roadwatch-driver"] || parsed.searchParams.get("driver") || "driver-1";
  return typeof candidate === "string" && driverIds.includes(candidate) ? candidate : null;
}

function targetFor(request, response) {
  const driverId = driverFor(request);
  if (!driverId) {
    response.writeHead(400, { "content-type": "application/json", "cache-control": "no-store" });
    response.end(JSON.stringify({ detail: "Driver không hợp lệ" }));
    return null;
  }
  const target = origins.get(driverId);
  if (!target) {
    response.writeHead(503, { "content-type": "application/json", "cache-control": "no-store" });
    response.end(JSON.stringify({ detail: `${driverId} chưa được cấu hình` }));
    return null;
  }
  return target;
}

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "public");
const app = express();
const proxy = httpProxy.createProxyServer({ changeOrigin: true, proxyTimeout: 3_600_000, timeout: 3_600_000, ws: true, xfwd: true });
proxy.on("proxyReq", (proxyRequest, request) => {
  proxyRequest.setHeader("accept-encoding", "identity");
  if (["POST", "PUT", "PATCH", "DELETE"].includes(request.method || "") && !request.headers["content-length"] && !request.headers["transfer-encoding"]) proxyRequest.setHeader("content-length", "0");
});
proxy.on("error", (error, _request, response) => {
  console.error("RoadWatch edge proxy error", error.message);
  if (response && !response.headersSent) {
    response.writeHead(502, { "content-type": "application/json", "cache-control": "no-store" });
    response.end(JSON.stringify({ detail: "Driver edge service is unavailable" }));
  }
});

app.get("/gateway-health", (_request, response) => response.set("cache-control", "no-store").json({ status: "ok", service: "c3-app-162", configured_drivers: [...origins.keys()], max_upload_mb: maxUploadBytes / 1_048_576 }));
app.use(express.static(root, {
  index: false,
  maxAge: "1h",
  setHeaders: (response, filePath) => response.setHeader("Cache-Control", path.basename(filePath) === "index.html" ? "no-store" : "public, max-age=3600"),
}));
app.use((_request, response) => response.set("cache-control", "no-store").sendFile(path.join(root, "index.html")));

const server = http.createServer((request, response) => {
  const pathname = new URL(request.url || "/", "http://gateway.local").pathname;
  if (pathname === "/ws" || pathname.startsWith("/api/")) {
    if (request.method === "POST" && pathname === "/api/uploads" && Number.parseInt(request.headers["content-length"] || "0", 10) > maxUploadBytes) {
      response.writeHead(413, { "content-type": "application/json", "cache-control": "no-store" });
      response.end(JSON.stringify({ detail: `Video vượt giới hạn ${maxUploadBytes / 1_048_576} MB` }));
      return;
    }
    const target = targetFor(request, response);
    if (target) proxy.web(request, response, { target });
    return;
  }
  app(request, response);
});
server.on("upgrade", (request, socket, head) => {
  if (new URL(request.url || "/", "http://gateway.local").pathname !== "/ws") return socket.destroy();
  const driverId = driverFor(request);
  const target = driverId && origins.get(driverId);
  if (!target) return socket.destroy();
  proxy.ws(request, socket, head, { target });
});
server.listen(port, "0.0.0.0", () => console.log(`RoadWatch gateway listening on ${port}`));

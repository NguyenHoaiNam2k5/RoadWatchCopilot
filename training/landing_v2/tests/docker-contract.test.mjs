import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { join } from "node:path";

const read = (path) => readFileSync(join(process.cwd(), path), "utf8");

test("container builds the verified bundle and runs as non-root nginx", () => {
  const dockerfile = read("Dockerfile");

  assert.match(dockerfile, /FROM node:22-alpine AS build/);
  assert.match(dockerfile, /RUN npm ci/);
  assert.match(dockerfile, /RUN npm run verify/);
  assert.match(dockerfile, /FROM nginxinc\/nginx-unprivileged:/);
  assert.match(dockerfile, /VITE_DEMO_URL/);
  assert.match(dockerfile, /HEALTHCHECK/);
});

test("nginx serves the SPA with health and browser security controls", () => {
  const nginx = read("nginx.conf");

  assert.match(nginx, /listen 8080/);
  assert.match(nginx, /location = \/healthz/);
  assert.match(nginx, /try_files \$uri \$uri\/ \/index\.html/);
  assert.match(nginx, /Content-Security-Policy/);
  assert.match(nginx, /X-Content-Type-Options "nosniff"/);
});

test("compose limits privileges and exposes a configurable host port", () => {
  const compose = read("docker-compose.yml");

  assert.match(compose, /LANDING_PORT:-8080/);
  assert.match(compose, /read_only: true/);
  assert.match(compose, /no-new-privileges:true/);
  assert.match(compose, /cap_drop:\n\s+- ALL/);
});

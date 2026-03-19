#!/usr/bin/env node
"use strict";

const http = require("http");
const { createReadStream } = require("fs");
const fs = require("fs/promises");
const path = require("path");

const ROOT_DIR = path.resolve(__dirname, "..");
const PORT = Number.parseInt(process.env.PORT || process.argv[2] || "8080", 10);

const MIME_TYPES = {
  ".html": "text/html; charset=utf-8",
  ".js": "application/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".png": "image/png",
  ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg",
  ".gif": "image/gif",
  ".svg": "image/svg+xml",
  ".ogg": "audio/ogg",
  ".mp3": "audio/mpeg",
  ".wav": "audio/wav",
};

function toSafePath(urlPathname) {
  const decoded = decodeURIComponent(urlPathname || "/");
  const withIndex = decoded === "/" ? "/index.html" : decoded;
  const normalized = path
    .normalize(withIndex)
    .replace(/^([.]{2}[\\/])+/, "")
    .replace(/^\/+/, "");
  return normalized;
}

async function resolveFile(absolutePath) {
  try {
    const stats = await fs.stat(absolutePath);
    if (stats.isDirectory()) {
      return path.join(absolutePath, "index.html");
    }
    return absolutePath;
  } catch (_error) {
    return absolutePath;
  }
}

function sendJson(res, statusCode, payload) {
  const body = JSON.stringify(payload);
  res.writeHead(statusCode, {
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
  });
  res.end(body);
}

const server = http.createServer(async (req, res) => {
  const reqUrl = new URL(req.url || "/", `http://${req.headers.host || "localhost"}`);

  if (reqUrl.pathname === "/health") {
    return sendJson(res, 200, { ok: true, service: "static-server" });
  }

  if (reqUrl.pathname.startsWith("/api/")) {
    return sendJson(res, 503, {
      ok: false,
      message: "API non attiva in questo server statico. Avvia anche `npm run serve:api`.",
    });
  }

  const safePath = toSafePath(reqUrl.pathname);
  const absoluteCandidate = path.resolve(ROOT_DIR, safePath);

  if (!absoluteCandidate.startsWith(ROOT_DIR)) {
    res.writeHead(403, { "Content-Type": "text/plain; charset=utf-8" });
    res.end("Forbidden");
    return;
  }

  const filePath = await resolveFile(absoluteCandidate);

  try {
    const stats = await fs.stat(filePath);
    if (!stats.isFile()) {
      throw new Error("Not a file");
    }

    const ext = path.extname(filePath).toLowerCase();
    const mime = MIME_TYPES[ext] || "application/octet-stream";
    res.writeHead(200, {
      "Content-Type": mime,
      "Cache-Control": "no-store",
    });
    createReadStream(filePath).pipe(res);
  } catch (_error) {
    res.writeHead(404, { "Content-Type": "text/plain; charset=utf-8" });
    res.end("Not Found");
  }
});

server.listen(PORT, "127.0.0.1", () => {
  console.log(`BuggyBoy static server attivo su http://localhost:${PORT}`);
  console.log("Training ANN: aggiungi ?ann=1 all'URL (esempio: http://localhost:8080/?ann=1)");
});

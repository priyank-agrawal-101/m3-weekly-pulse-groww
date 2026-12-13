import assert from "node:assert/strict";
import test from "node:test";
import { spawn } from "node:child_process";
import { readFile } from "node:fs/promises";
import { randomBytes } from "node:crypto";
import path from "node:path";
import { encode } from "next-auth/jwt";
const root = path.resolve(process.cwd(), "..");
async function waitFor(url, child) {
  for (let attempt = 0; attempt < 100; attempt++) {
    if (child.exitCode !== null)
      throw new Error("Test service exited before readiness");
    try {
      if ((await fetch(url)).ok) return;
    } catch {}
    await new Promise((resolve) => setTimeout(resolve, 100));
  }
  throw new Error("Test service did not become ready");
}
function start(command, args, env) {
  const child = spawn(command, args, {
    cwd: process.cwd(),
    env: { ...process.env, ...env },
    stdio: "ignore",
  });
  child.on("error", () => {});
  return child;
}
async function stop(child) {
  if (child.exitCode !== null) return;
  child.kill("SIGTERM");
  await new Promise((resolve) => {
    child.once("exit", resolve);
    setTimeout(() => {
      child.kill("SIGKILL");
      resolve();
    }, 2000).unref();
  });
}

test(
  "owner session gates real frontend-to-Python reads without exposing service secrets",
  { timeout: 30000 },
  async () => {
    const token = randomBytes(32).toString("hex");
    const secret = randomBytes(32).toString("hex");
    const snapshot = path.join(process.cwd(), ".data/dashboard.json");
    const expected = JSON.parse(await readFile(snapshot, "utf8"));
    const api = start(
      path.join(root, ".venv/bin/python"),
      ["-m", "groww_pulse.api.app"],
      {
        M3_API_TOKEN: token,
        M3_API_SNAPSHOT: snapshot,
        M3_API_HOST: "127.0.0.1",
        PORT: "8005",
      },
    );
    let frontend;
    try {
      await waitFor("http://127.0.0.1:8005/readyz", api);
      frontend = start(
        process.execPath,
        [
          "node_modules/next/dist/bin/next",
          "start",
          "--hostname",
          "127.0.0.1",
          "--port",
          "3005",
        ],
        {
          M3_API_URL: "http://127.0.0.1:8005",
          M3_API_TOKEN: token,
          M3_API_ALLOW_LOCAL: "true",
          NEXTAUTH_SECRET: secret,
          NEXTAUTH_URL: "http://127.0.0.1:3005",
          M3_OWNER_EMAILS: "owner@example.com",
          GOOGLE_CLIENT_ID: "fixture-client-not-a-live-oauth-client",
          GOOGLE_CLIENT_SECRET: "fixture-secret-not-a-live-oauth-secret",
          VERCEL: "",
        },
      );
      await waitFor("http://127.0.0.1:3005", frontend);
      const anonymous = await (await fetch("http://127.0.0.1:3005")).text();
      assert.match(anonymous, /Continue with Google/);
      assert.doesNotMatch(anonymous, /Feedback with a/);
      const denied = await encode({
        secret,
        token: { email: "other@example.com", name: "Other" },
      });
      const deniedHtml = await (
        await fetch("http://127.0.0.1:3005", {
          headers: { Cookie: "next-auth.session-token=" + denied },
        })
      ).text();
      assert.match(deniedHtml, /Continue with Google/);
      assert.doesNotMatch(deniedHtml, /Feedback with a/);
      const approved = await encode({
        secret,
        token: { email: "owner@example.com", name: "Fixture owner" },
      });
      const response = await fetch("http://127.0.0.1:3005", {
        headers: { Cookie: "next-auth.session-token=" + approved },
      });
      const html = await response.text();
      assert.equal(response.status, 200);
      assert.match(html, /Feedback with a/);
      assert.match(html, /Sign out/);
      assert.match(html, new RegExp(expected.latest_week));
      assert.ok(!html.includes(token) && !html.includes(secret));
      assert.equal(
        (await fetch("http://127.0.0.1:8005/v1/dashboard")).status,
        401,
      );
    } finally {
      if (frontend) await stop(frontend);
      await stop(api);
    }
  },
);

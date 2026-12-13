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
  "public reads and owner administration use separate scopes without exposing secrets",
  { timeout: 30000 },
  async () => {
    const token = randomBytes(32).toString("hex");
    const secret = randomBytes(32).toString("hex");
    const readToken = randomBytes(32).toString("hex");
    const emailToken = randomBytes(32).toString("hex");
    const snapshot = path.join(process.cwd(), ".data/dashboard.json");
    const expected = JSON.parse(await readFile(snapshot, "utf8"));
    const api = start(
      path.join(root, ".venv/bin/python"),
      ["-m", "groww_pulse.api.app"],
      {
        M3_API_TOKEN: token,
        M3_PUBLIC_READ_TOKEN: readToken,
        M3_PUBLIC_EMAIL_TOKEN: emailToken,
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
          M3_PUBLIC_READ_TOKEN: readToken,
          M3_PUBLIC_EMAIL_TOKEN: emailToken,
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
      assert.match(anonymous, /Feedback with a/);
      assert.match(anonymous, /Owner sign-in/);
      assert.ok(
        !anonymous.includes(token) &&
          !anonymous.includes(readToken) &&
          !anonymous.includes(secret),
      );
      assert.doesNotMatch(anonymous, /document_url|execution_id|analysis_id/);
      const anonymousAdmin = await (
        await fetch("http://127.0.0.1:3005/admin")
      ).text();
      assert.match(anonymousAdmin, /Continue with Google/);
      const badOrigin = await fetch("http://127.0.0.1:3005/api/report-email", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Origin: "https://attacker.example",
        },
        body: "{}",
      });
      assert.equal(badOrigin.status, 403);
      const validOrigin = await fetch(
        "http://127.0.0.1:3005/api/report-email",
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            Origin: "http://127.0.0.1:3005",
          },
          body: "{}",
        },
      );
      assert.equal(validOrigin.status, 503);
      assert.deepEqual(await validOrigin.json(), {
        error: "EMAIL_UNAVAILABLE",
        enabled: false,
      });
      const oversized = await fetch("http://127.0.0.1:3005/api/report-email", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Origin: "http://127.0.0.1:3005",
        },
        body: "a".repeat(2049),
      });
      assert.equal(oversized.status, 413);
      const denied = await encode({
        secret,
        token: { email: "other@example.com", name: "Other" },
      });
      const deniedHtml = await (
        await fetch("http://127.0.0.1:3005/admin", {
          headers: { Cookie: "next-auth.session-token=" + denied },
        })
      ).text();
      assert.match(deniedHtml, /Continue with Google/);
      assert.doesNotMatch(deniedHtml, /Feedback with a/);
      const approved = await encode({
        secret,
        token: { email: "owner@example.com", name: "Fixture owner" },
      });
      const response = await fetch("http://127.0.0.1:3005/admin", {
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

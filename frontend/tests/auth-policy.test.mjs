import assert from "node:assert/strict";
import test from "node:test";
import { allowedGoogleOwner, ownerEmails } from "../src/lib/auth-policy.ts";
import { apiConfiguration } from "../src/lib/api-config.ts";
import { remoteDashboard } from "../src/lib/remote-data.ts";
const owners = ownerEmails(" Owner@example.com,owner@example.com ");
const token = "fixture-only-service-credential-123456789";

test("only the verified matching Google owner is allowed", () => {
  assert.deepEqual(owners, ["owner@example.com"]);
  assert.equal(
    allowedGoogleOwner(
      "google",
      "OWNER@example.com",
      "owner@example.com",
      true,
      owners,
    ),
    true,
  );
  for (const candidate of [
    ["github", "owner@example.com", "owner@example.com", true],
    ["google", "owner@example.com", "owner@example.com", false],
    ["google", "owner@example.com", "owner@example.com", "true"],
    ["google", "other@example.com", "other@example.com", true],
    ["google", "owner@example.com", "other@example.com", true],
    ["google", null, "owner@example.com", true],
  ])
    assert.equal(allowedGoogleOwner(...candidate, owners), false);
  assert.equal(
    allowedGoogleOwner(
      "google",
      "owner@example.com",
      "owner@example.com",
      true,
      [],
    ),
    false,
  );
});

test("hosted and configured API modes fail closed", () => {
  assert.equal(apiConfiguration({}), null);
  assert.throws(() => apiConfiguration({ hosted: "1" }));
  assert.throws(() => apiConfiguration({ url: "https://api.example.com" }));
  for (const url of [
    "http://api.example.com",
    "https://name:password@api.example.com",
    "https://api.example.com?token=x",
    "https://api.example.com/path",
    "https://api.example.com#x",
  ])
    assert.throws(() => apiConfiguration({ url, token }));
  assert.deepEqual(
    apiConfiguration({ url: "https://api.example.com", token }),
    { url: "https://api.example.com", token },
  );
  assert.throws(() =>
    apiConfiguration({ url: "http://127.0.0.1:8003", token }),
  );
  assert.equal(
    apiConfiguration({
      url: "http://127.0.0.1:8003",
      token,
      allowLocal: "true",
    }).url,
    "http://127.0.0.1:8003",
  );
});

test("server fetch uses private credentials and preserves selected dashboard", async () => {
  const data = {
    version: "frontend-1",
    latest_week: "2026-W49",
    weeks: [{ week: "2026-W49" }],
  };
  const result = await remoteDashboard(
    { url: "https://api.example.com", token },
    async (url, options) => {
      assert.equal(url, "https://api.example.com/v1/dashboard");
      assert.equal(options.headers.Authorization, "Bearer " + token);
      assert.equal(options.cache, "no-store");
      assert.equal(options.redirect, "error");
      return new Response(JSON.stringify(data), {
        headers: { "Content-Type": "application/json" },
      });
    },
  );
  assert.deepEqual(result, data);
  assert.equal(JSON.stringify(result).includes(token), false);
});

test("remote errors are not rendered or replaced by local data", async () => {
  for (const status of [401, 403, 503]) {
    await assert.rejects(
      remoteDashboard(
        { url: "https://api.example.com", token },
        async () => new Response("private provider error " + token, { status }),
      ),
      (error) => !error.message.includes(token),
    );
  }
  await assert.rejects(
    remoteDashboard(
      { url: "https://api.example.com", token },
      async () =>
        new Response("html", { headers: { "Content-Type": "text/html" } }),
    ),
  );
  await assert.rejects(
    remoteDashboard(
      { url: "https://api.example.com", token },
      async () =>
        new Response('{"version":"wrong"}', {
          headers: { "Content-Type": "application/json" },
        }),
    ),
  );
});

test("response size is bounded even without a content length", async () => {
  await assert.rejects(
    remoteDashboard(
      { url: "https://api.example.com", token },
      async () =>
        new Response(new Uint8Array(8 * 1024 * 1024 + 1), {
          headers: { "Content-Type": "application/json" },
        }),
    ),
    /exceeds its limit/,
  );
});

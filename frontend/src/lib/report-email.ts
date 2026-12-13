import "server-only";
import { createHmac } from "node:crypto";
import { isIP } from "node:net";
import { apiConfiguration } from "./api-config";

function reply(value: unknown, status = 200) {
  return Response.json(value, {
    status,
    headers: { "Cache-Control": "no-store" },
  });
}

export async function proxyEmail(
  request: Request,
  receipt?: string,
): Promise<Response> {
  try {
    if (!process.env.M3_PUBLIC_EMAIL_TOKEN)
      return reply({ error: "EMAIL_UNAVAILABLE", enabled: false }, 503);
    const config = apiConfiguration({
      url: process.env.M3_API_URL,
      token: process.env.M3_PUBLIC_EMAIL_TOKEN,
      hosted: process.env.VERCEL,
      allowLocal: process.env.M3_API_ALLOW_LOCAL,
    });
    if (!config)
      return reply({ error: "EMAIL_UNAVAILABLE", enabled: false }, 503);
    const headers: Record<string, string> = {
      Authorization: "Bearer " + config.token,
    };
    let body: string | undefined;
    if (request.method === "POST") {
      const expected = process.env.M3_PUBLIC_ORIGIN || process.env.NEXTAUTH_URL;
      if (
        !expected ||
        request.headers.get("origin") !== new URL(expected).origin ||
        request.headers.get("sec-fetch-site") === "cross-site"
      )
        return reply({ error: "ORIGIN_DENIED" }, 403);
      if (!request.headers.get("content-type")?.startsWith("application/json"))
        return reply({ error: "INVALID_REQUEST" }, 415);
      const reader = request.body?.getReader();
      if (!reader) return reply({ error: "INVALID_REQUEST" }, 400);
      const chunks: Uint8Array[] = [];
      let size = 0;
      try {
        for (;;) {
          const { value, done } = await reader.read();
          if (done) break;
          size += value.length;
          if (size > 2048) {
            await reader.cancel();
            return reply({ error: "REQUEST_TOO_LARGE" }, 413);
          }
          chunks.push(value);
        }
      } finally {
        reader.releaseLock();
      }
      body = Buffer.concat(chunks).toString("utf8");
      headers["Content-Type"] = "application/json";
      // This header is supplied by Vercel, not accepted from the request body.
      const address = process.env.VERCEL
        ? request.headers.get("x-vercel-forwarded-for")?.split(",")[0].trim()
        : "127.0.0.1";
      if (!address || !isIP(address))
        return reply({ error: "INVALID_CLIENT" }, 400);
      headers["X-M3-Client"] = createHmac("sha256", config.token)
        .update(address)
        .digest("hex");
    }
    if (receipt && !/^[A-Za-z0-9_-]{43}$/.test(receipt))
      return reply({ error: "INVALID_RECEIPT" }, 400);
    const upstream = await fetch(
      config.url + "/v1/public/email" + (receipt ? "/" + receipt : ""),
      {
        method: request.method,
        headers,
        body,
        cache: "no-store",
        redirect: "error",
        signal: AbortSignal.timeout(10000),
      },
    );
    const text = await upstream.text();
    if (
      text.length > 8192 ||
      !upstream.headers.get("content-type")?.includes("application/json")
    )
      throw new Error("Invalid response");
    const value = JSON.parse(text);
    // The private API returns only public delivery states; never forward provider diagnostics.
    const allowed = [
      "error",
      "enabled",
      "receipt",
      "state",
      "limit",
      "remaining",
      "resets_at",
      "timezone",
    ];
    return reply(
      Object.fromEntries(
        Object.entries(value).filter(([key]) => allowed.includes(key)),
      ),
      upstream.status,
    );
  } catch {
    return reply({ error: "EMAIL_UNAVAILABLE", enabled: false }, 503);
  }
}

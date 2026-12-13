import type { DashboardData } from "./contracts";
const MAX_BYTES = 8 * 1024 * 1024;
export function validateDashboard(data: DashboardData): DashboardData {
  if (
    data.version !== "frontend-1" ||
    !Array.isArray(data.weeks) ||
    !data.weeks.length ||
    data.weeks.length > 52 ||
    !data.weeks.some((w) => w.week === data.latest_week)
  )
    throw new Error("The report data could not be validated.");
  return data;
}
export async function remoteDashboard(
  config: { url: string; token: string },
  request: typeof fetch = fetch,
  endpoint = "/v1/dashboard",
): Promise<DashboardData> {
  const result = await request(config.url + endpoint, {
    headers: { Authorization: "Bearer " + config.token },
    cache: "no-store",
    redirect: "error",
    signal: AbortSignal.timeout(10000),
  });
  if (!result.ok)
    throw new Error("The workspace API could not load the selected reports.");
  if (!result.headers.get("content-type")?.includes("application/json"))
    throw new Error("The workspace API returned an invalid response.");
  if (Number(result.headers.get("content-length")) > MAX_BYTES)
    throw new Error("The workspace API response exceeds its limit.");
  const reader = result.body?.getReader();
  if (!reader) throw new Error("The workspace API returned no report data.");
  const chunks: Uint8Array[] = [];
  let size = 0;
  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      size += value.byteLength;
      if (size > MAX_BYTES)
        throw new Error("The workspace API response exceeds its limit.");
      chunks.push(value);
    }
  } catch (error) {
    await reader.cancel();
    throw error;
  } finally {
    reader.releaseLock();
  }
  const bytes = new Uint8Array(size);
  let offset = 0;
  for (const chunk of chunks) {
    bytes.set(chunk, offset);
    offset += chunk.byteLength;
  }
  return validateDashboard(JSON.parse(new TextDecoder().decode(bytes)));
}

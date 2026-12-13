import "server-only";
import { readFile, stat } from "node:fs/promises";
import path from "node:path";
import type { DashboardData, DeliveryHistory } from "./contracts";
import { apiConfiguration } from "./api-config";
import { publicDashboard, reportVersion } from "./public-data";
import { remoteDashboard, validateDashboard } from "./remote-data";

export async function loadDashboard(
  owner = false,
): Promise<DashboardData | null> {
  const connection = apiConfiguration({
    url: process.env.M3_API_URL,
    token: owner ? process.env.M3_API_TOKEN : process.env.M3_PUBLIC_READ_TOKEN,
    hosted: process.env.VERCEL,
    allowLocal: process.env.M3_API_ALLOW_LOCAL,
  });
  if (connection) {
    const data = await remoteDashboard(
      connection,
      fetch,
      owner ? "/v1/dashboard" : "/v1/public/dashboard",
    );
    return owner
      ? {
          ...data,
          weeks: data.weeks.map((week) => ({
            ...week,
            report_version: reportVersion(week),
          })),
        }
      : publicDashboard(data);
  }
  const file = path.join(process.cwd(), ".data", "dashboard.json");
  try {
    if ((await stat(file)).size > 8 * 1024 * 1024)
      throw new Error("Snapshot exceeds limit");
    const data = validateDashboard(
      JSON.parse(await readFile(file, "utf8")) as DashboardData,
    );
    return owner
      ? {
          ...data,
          weeks: data.weeks.map((week) => ({
            ...week,
            report_version: reportVersion(week),
          })),
        }
      : publicDashboard(data);
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code === "ENOENT") return null;
    throw new Error(
      "The saved reports could not be loaded. Check the workspace connection and retry.",
    );
  }
}

export async function loadDeliveryHistory(): Promise<DeliveryHistory | null> {
  try {
    const config = apiConfiguration({
      url: process.env.M3_API_URL,
      token: process.env.M3_API_TOKEN,
      hosted: process.env.VERCEL,
      allowLocal: process.env.M3_API_ALLOW_LOCAL,
    });
    if (!config) return { enabled: false, items: [] };
    const result = await fetch(config.url + "/v1/email-deliveries", {
      headers: { Authorization: "Bearer " + config.token },
      cache: "no-store",
      redirect: "error",
      signal: AbortSignal.timeout(10000),
    });
    if (!result.ok) return null;
    const text = await result.text();
    if (text.length > 65536) return null;
    const value = JSON.parse(text);
    if (
      typeof value.enabled !== "boolean" ||
      !Array.isArray(value.items) ||
      value.items.length > 90
    )
      return null;
    return value as DeliveryHistory;
  } catch {
    return null;
  }
}

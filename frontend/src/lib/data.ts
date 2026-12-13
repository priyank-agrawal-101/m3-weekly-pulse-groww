import "server-only";
import { readFile, stat } from "node:fs/promises";
import path from "node:path";
import type { DashboardData } from "./contracts";
import { apiConfiguration } from "./api-config";
import { remoteDashboard, validateDashboard } from "./remote-data";

export async function loadDashboard(): Promise<DashboardData | null> {
  const connection = apiConfiguration({
    url: process.env.M3_API_URL,
    token: process.env.M3_API_TOKEN,
    hosted: process.env.VERCEL,
    allowLocal: process.env.M3_API_ALLOW_LOCAL,
  });
  if (connection) return remoteDashboard(connection);
  const file = path.join(process.cwd(), ".data", "dashboard.json");
  try {
    if ((await stat(file)).size > 8 * 1024 * 1024)
      throw new Error("Snapshot exceeds limit");
    return validateDashboard(
      JSON.parse(await readFile(file, "utf8")) as DashboardData,
    );
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code === "ENOENT") return null;
    throw new Error(
      "The saved reports could not be loaded. Check the workspace connection and retry.",
    );
  }
}

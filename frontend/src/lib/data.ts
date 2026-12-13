import "server-only";
import { readFile, stat } from "node:fs/promises";
import path from "node:path";
import type { DashboardData } from "./contracts";

export async function loadDashboard(): Promise<DashboardData | null> {
  const file = path.join(process.cwd(), ".data", "dashboard.json");
  try {
    if ((await stat(file)).size > 8 * 1024 * 1024)
      throw new Error("Snapshot exceeds limit");
    const data: DashboardData = JSON.parse(await readFile(file, "utf8"));
    if (
      data.version !== "frontend-1" ||
      !Array.isArray(data.weeks) ||
      !data.weeks.length ||
      data.weeks.length > 52 ||
      !data.weeks.some((w) => w.week === data.latest_week)
    )
      throw new Error("Snapshot contract invalid");
    return data;
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code === "ENOENT") return null;
    throw new Error(
      "The local snapshot could not be loaded. Refresh it and retry.",
    );
  }
}

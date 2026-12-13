import { createHash } from "node:crypto";
import type { DashboardData, Week } from "./contracts";

export function reportVersion(week: Week): string {
  return createHash("sha256")
    .update(week.week + "\n" + week.markdown)
    .digest("hex");
}

export function publicDashboard(data: DashboardData): DashboardData {
  return {
    version: data.version,
    generated_at: data.generated_at,
    latest_week: data.latest_week,
    weeks: data.weeks.map((week) => {
      const { run: _run, ...publicWeek } = week;
      const {
        analysis_id: _analysis,
        execution_id: _execution,
        ...pulse
      } = week.pulse;
      return { ...publicWeek, pulse, report_version: reportVersion(week) };
    }),
  };
}

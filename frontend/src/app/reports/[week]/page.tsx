import { notFound } from "next/navigation";
import Dashboard from "@/components/dashboard";
import { loadDashboard } from "@/lib/data";

export const dynamic = "force-dynamic";
export default async function Report({
  params,
}: {
  params: Promise<{ week: string }>;
}) {
  const { week } = await params;
  if (!/^\d{4}-W\d{2}$/.test(week)) notFound();
  const data = await loadDashboard();
  if (!data || !data.weeks.some((item) => item.week === week)) notFound();
  return (
    <Dashboard data={data} initialWeek={week} initialPage="Weekly pulse" />
  );
}

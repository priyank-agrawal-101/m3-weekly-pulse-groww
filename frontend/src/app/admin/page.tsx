import Dashboard from "@/components/dashboard";
import OwnerSignIn from "@/components/owner-sign-in";
import { authConfigured, ownerSession } from "@/lib/auth";
import { loadDashboard, loadDeliveryHistory } from "@/lib/data";

export const dynamic = "force-dynamic";
export default async function Admin({
  searchParams,
}: {
  searchParams: Promise<{ error?: string }>;
}) {
  if (!(await ownerSession())) {
    return (
      <OwnerSignIn
        configured={authConfigured()}
        failed={Boolean((await searchParams).error)}
      />
    );
  }
  const data = await loadDashboard(true);
  if (!data) throw new Error("No saved reports are available.");
  return (
    <Dashboard
      data={data}
      deliveries={await loadDeliveryHistory()}
      ownerMode
      apiConnected={Boolean(process.env.M3_API_URL)}
    />
  );
}

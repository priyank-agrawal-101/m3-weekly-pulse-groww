import OwnerSignIn from "@/components/owner-sign-in";
import {
  authConfigured,
  ownerAuthenticationRequired,
  ownerSession,
} from "@/lib/auth";
import { loadDashboard } from "@/lib/data";
import Dashboard from "@/components/dashboard";
export const dynamic = "force-dynamic";
export default async function Page({
  searchParams,
}: {
  searchParams: Promise<{ error?: string }>;
}) {
  if (ownerAuthenticationRequired() && !(await ownerSession())) {
    const query = await searchParams;
    return (
      <OwnerSignIn
        configured={authConfigured()}
        failed={Boolean(query.error)}
      />
    );
  }
  const data = await loadDashboard();
  if (!data)
    return (
      <main className="setup">
        <span className="eyebrow">M3 / LOCAL SETUP</span>
        <h1>Your reviews, in focus.</h1>
        <p>
          No saved frontend snapshot is available. Export the selected M3
          reports to get started.
        </p>
        <code>npm run data:refresh</code>
        <p>
          Run this from the frontend folder, then reload. Saved reports and
          secondary labels are required. No sample numbers are substituted.
        </p>
        <a className="button primary" href="/">
          Reload dashboard
        </a>
      </main>
    );
  return (
    <Dashboard data={data} apiConnected={Boolean(process.env.M3_API_URL)} />
  );
}

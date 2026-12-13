import { proxyEmail } from "@/lib/report-email";
export const dynamic = "force-dynamic";
export async function GET(
  request: Request,
  { params }: { params: Promise<{ receipt: string }> },
) {
  return proxyEmail(request, (await params).receipt);
}

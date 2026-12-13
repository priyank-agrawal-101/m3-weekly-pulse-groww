import { proxyEmail } from "@/lib/report-email";
export const dynamic = "force-dynamic";
export const GET = (request: Request) => proxyEmail(request);
export const POST = (request: Request) => proxyEmail(request);

import NextAuth from "next-auth";
import { NextResponse, type NextRequest } from "next/server";
import { authConfigured, authOptions } from "@/lib/auth";
const handler = NextAuth(authOptions);
async function handle(
  request: NextRequest,
  context: { params: Promise<{ nextauth: string[] }> },
) {
  if (!authConfigured())
    return NextResponse.json(
      { error: "SIGN_IN_NOT_CONFIGURED" },
      { status: 503, headers: { "Cache-Control": "private, no-store" } },
    );
  return handler(request, { params: await context.params });
}
export { handle as GET, handle as POST };

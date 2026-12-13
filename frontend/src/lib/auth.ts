import "server-only";
import { getServerSession, type NextAuthOptions } from "next-auth";
import GoogleProvider from "next-auth/providers/google";
import { allowedGoogleOwner, ownerEmails } from "./auth-policy";

export function authConfigured(): boolean {
  return Boolean(
    process.env.GOOGLE_CLIENT_ID &&
    process.env.GOOGLE_CLIENT_SECRET &&
    process.env.NEXTAUTH_SECRET &&
    process.env.NEXTAUTH_SECRET.length >= 32 &&
    ownerEmails(process.env.M3_OWNER_EMAILS).length,
  );
}
export function ownerAuthenticationRequired(): boolean {
  return Boolean(process.env.M3_API_URL || process.env.VERCEL);
}
export const authOptions: NextAuthOptions = {
  secret: process.env.NEXTAUTH_SECRET,
  providers: [
    GoogleProvider({
      clientId: process.env.GOOGLE_CLIENT_ID ?? "",
      clientSecret: process.env.GOOGLE_CLIENT_SECRET ?? "",
      authorization: { params: { scope: "openid email profile" } },
    }),
  ],
  session: { strategy: "jwt", maxAge: 8 * 60 * 60 },
  pages: { signIn: "/", error: "/" },
  callbacks: {
    async signIn({ user, account, profile }) {
      return allowedGoogleOwner(
        account?.provider,
        user.email,
        profile?.email,
        profile && "email_verified" in profile
          ? profile.email_verified
          : undefined,
        ownerEmails(process.env.M3_OWNER_EMAILS),
      );
    },
  },
};
export async function ownerSession() {
  if (!authConfigured()) return null;
  const session = await getServerSession(authOptions);
  const email = session?.user?.email?.trim().toLowerCase();
  return email && ownerEmails(process.env.M3_OWNER_EMAILS).includes(email)
    ? session
    : null;
}

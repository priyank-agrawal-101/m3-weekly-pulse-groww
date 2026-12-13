"use client";
import { signIn } from "next-auth/react";
export default function OwnerSignIn({
  configured,
  failed,
}: {
  configured: boolean;
  failed: boolean;
}) {
  return (
    <main className="setup">
      <span className="eyebrow">M3 / REVIEW INTELLIGENCE</span>
      <h1>Your reviews, in focus.</h1>
      <p>
        Sign in with your approved Google account to access weekly reports and
        product insights.
      </p>
      {failed && (
        <p role="alert">
          Sign-in could not be completed. Use the approved owner account and try
          again.
        </p>
      )}
      <button
        className="primary"
        disabled={!configured}
        onClick={() => signIn("google", { callbackUrl: "/" })}
      >
        Continue with Google
      </button>
      {!configured && (
        <p>
          Owner sign-in setup is required before this workspace can be opened.
        </p>
      )}
      <p className="footnote">A learning project by Priyank Agrawal.</p>
    </main>
  );
}

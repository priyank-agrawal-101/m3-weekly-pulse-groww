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
        Sign in with your approved Google account to manage the workspace.
        Reports and analytics are open to everyone.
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
        onClick={() => signIn("google", { callbackUrl: "/admin" })}
      >
        Continue with Google
      </button>
      {!configured && (
        <p>
          Owner sign-in is currently unavailable. Public reports remain
          accessible.
        </p>
      )}
      <a href="/" className="text-button">
        Browse public reports →
      </a>
      <p className="footnote">A learning project by Priyank Agrawal.</p>
    </main>
  );
}

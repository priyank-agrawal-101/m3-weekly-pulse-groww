"use client";
export default function Error({ reset }: { reset: () => void }) {
  return (
    <main className="setup" role="alert">
      <h1>We couldn’t load this report.</h1>
      <p>Check the workspace connection and try again.</p>
      <button className="primary" onClick={reset}>
        Try again
      </button>
    </main>
  );
}

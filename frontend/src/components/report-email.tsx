"use client";
import { useEffect, useRef, useState } from "react";

const states: Record<string, string> = {
  QUEUED: "Your report is queued for delivery.",
  IN_FLIGHT: "Sending your report…",
  SENT: "Your report has been sent.",
  UNKNOWN:
    "We’re checking the delivery outcome. Submitting again will check the same request without sending another copy.",
  FAILED: "The report could not be sent. Please try again tomorrow.",
  EXPIRED:
    "This request expired at midnight IST. You can submit a new request today.",
};
const errors: Record<string, string> = {
  DAILY_LIMIT_REACHED:
    "Today’s three email slots have been used. Please try after midnight IST.",
  REPORT_CHANGED: "This report has changed. Refresh the page before sending.",
  TOO_MANY_REQUESTS: "Please wait a minute before trying again.",
  INVALID_REQUEST: "Enter one valid email address.",
};
export default function ReportEmail({
  week,
  version,
}: {
  week: string;
  version: string;
}) {
  const [email, setEmail] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [remaining, setRemaining] = useState<number | null>(null);
  const [enabled, setEnabled] = useState(false);
  const [receipt, setReceipt] = useState("");
  const [state, setState] = useState("");
  const key = useRef("");
  const storageKey = `m3-email:${week}:${version}`;
  useEffect(() => {
    const controller = new AbortController();
    fetch("/api/report-email", { signal: controller.signal, cache: "no-store" })
      .then((r) => r.json())
      .then((value) => {
        setEnabled(value.enabled === true);
        setRemaining(value.remaining ?? null);
      })
      .catch(() => setEnabled(false));
    try {
      const saved = sessionStorage.getItem(storageKey);
      if (saved) {
        setReceipt(saved);
        setState("QUEUED");
      }
    } catch {}
    return () => controller.abort();
  }, [storageKey]);
  useEffect(() => {
    if (!receipt || !["QUEUED", "IN_FLIGHT", "UNKNOWN"].includes(state)) return;
    let attempts = 0;
    const controller = new AbortController();
    const poll = async () => {
      try {
        const result = await fetch(`/api/report-email/${receipt}`, {
          cache: "no-store",
          signal: controller.signal,
        });
        const value = await result.json();
        if (result.ok && states[value.state]) {
          setState(value.state);
          setMessage(states[value.state]);
        }
      } catch {}
      attempts++;
      if (attempts >= 20) clearInterval(timer);
    };
    const timer = setInterval(poll, state === "UNKNOWN" ? 15000 : 3000);
    void poll();
    return () => {
      clearInterval(timer);
      controller.abort();
    };
  }, [receipt, state]);
  return (
    <section className="report-email">
      <h3>Email this report</h3>
      <p className="footnote">
        Up to 3 report emails daily, shared by all visitors. Resets at midnight
        IST.
      </p>
      {remaining !== null && (
        <p className="footnote">
          {remaining} {remaining === 1 ? "slot" : "slots"} available today.
        </p>
      )}
      <form
        onSubmit={async (event) => {
          event.preventDefault();
          setBusy(true);
          setMessage("");
          key.current ||= crypto.randomUUID();
          try {
            const result = await fetch("/api/report-email", {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({
                recipient: email.trim(),
                week,
                report_version: version,
                request_id: key.current,
              }),
            });
            const value = await result.json();
            if (!result.ok) {
              if (value.error === "DAILY_LIMIT_REACHED") setRemaining(0);
              setMessage(
                errors[value.error] ||
                  "Email delivery is temporarily unavailable.",
              );
            } else {
              void fetch("/api/report-email", {
                cache: "no-store",
                signal: AbortSignal.timeout(10000),
              })
                .then((response) => response.json())
                .then((quota) => {
                  if (typeof quota.remaining === "number")
                    setRemaining(quota.remaining);
                })
                .catch(() => {});
              setReceipt(value.receipt);
              setState(value.state);
              setMessage(
                states[value.state] || "Your request has been recorded.",
              );
              try {
                sessionStorage.setItem(storageKey, value.receipt);
              } catch {}
            }
          } catch {
            setMessage(
              "We couldn’t confirm your request. Retry with the same address to check it safely.",
            );
          } finally {
            setBusy(false);
          }
        }}
      >
        <label htmlFor="report-recipient">Your email address</label>
        <input
          id="report-recipient"
          type="email"
          required
          maxLength={254}
          autoComplete="email"
          value={email}
          onChange={(event) => {
            setEmail(event.target.value);
            key.current = "";
          }}
          disabled={busy}
        />
        <button className="primary full" disabled={busy || !enabled}>
          {busy ? "Requesting…" : "Email this report"}
        </button>
      </form>
      {!enabled && (
        <p className="footnote">
          Email delivery is currently unavailable. You can download the report
          above.
        </p>
      )}
      <p role="status" aria-live="polite">
        {message}
      </p>
    </section>
  );
}

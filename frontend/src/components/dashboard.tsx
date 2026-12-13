"use client";

import { useEffect, useRef, useState } from "react";
import ReportEmail from "./report-email";
import { signOut } from "next-auth/react";
import type {
  Analytics,
  DashboardData,
  DeliveryHistory,
  Distribution,
  Evidence,
  Group,
  Scope,
  Sentiment,
  Week,
} from "@/lib/contracts";

const pages = [
  "Overview",
  "Weekly pulse",
  "Trends",
  "Product insights",
  "Run history",
  "Settings",
  "Methodology",
] as const;
type Page = (typeof pages)[number];
const scopeNames: Record<Scope, string> = {
  google_play: "Google Play",
  app_store: "Apple App Store",
  all_stores: "Both stores",
};
const sentiments: Sentiment[] = [
  "positive",
  "negative",
  "neutral",
  "mixed",
  "uncertain",
];
const colors: Record<Sentiment, string> = {
  positive: "#23836d",
  negative: "#cf3165",
  neutral: "#8995a8",
  mixed: "#a56c21",
  uncertain: "#8475bb",
};
const shortThemes: Record<string, string> = {
  usability_and_user_onboarding: "Experience & support",
  app_performance_issues: "Performance & reliability",
  feature_requests: "Feature requests",
  pricing_and_extra_charges: "Pricing & charges",
  payment_upi_and_verification_issues: "Payments & verification",
};
const pct = (value: number) => `${(value * 100).toFixed(1)}%`;
const pp = (value: number) => `${value > 0 ? "+" : ""}${value.toFixed(2)} pp`;
const human = (value: string) =>
  value.replaceAll("_", " ").replaceAll("-", " ");
const date = (value: string) =>
  new Intl.DateTimeFormat("en-IN", {
    month: "short",
    day: "numeric",
    timeZone: "Asia/Kolkata",
  }).format(new Date(value.length === 10 ? `${value}T12:00:00+05:30` : value));
const period = (w: Week) =>
  `${date(w.pulse.week_start)} – ${date(w.pulse.week_end)}, ${w.pulse.week_end.slice(0, 4)}`;

function Icon({ index, size = 20 }: { index: number; size?: number }) {
  const shapes = [
    "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
    "M6 3h12v18H6z M9 8h6 M9 12h6 M9 16h4",
    "M3 18l6-7 5 3 7-10 M3 3v18h18",
    "M9 18h6 M10 21h4 M8 14a7 7 0 1 1 8 0l-1 2H9z",
    "M4 4h16v16H4z M8 8h8 M8 12h8 M8 16h4",
    "M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8 M12 3v2 M12 19v2 M3 12h2 M19 12h2 M6 6l1 1 M17 17l1 1 M6 18l1-1 M17 7l1-1",
    "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18 M12 10v6 M12 7h.01",
  ];
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.5"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d={shapes[index]} />
    </svg>
  );
}
function Badge({
  children,
  tone = "soft",
}: {
  children: React.ReactNode;
  tone?: string;
}) {
  return <span className={`badge ${tone}`}>{children}</span>;
}
function Panel({
  title,
  subtitle,
  children,
  className = "",
  action,
}: {
  title: string;
  subtitle?: string;
  children: React.ReactNode;
  className?: string;
  action?: React.ReactNode;
}) {
  return (
    <section className={`panel ${className}`}>
      <div className="panel-heading">
        <div>
          <h2>{title}</h2>
          {subtitle && <p>{subtitle}</p>}
        </div>
        {action}
      </div>
      {children}
    </section>
  );
}
function Empty({ children }: { children: React.ReactNode }) {
  return (
    <div className="empty">
      <span aria-hidden="true">◌</span>
      <p>{children}</p>
    </div>
  );
}
function Stat({
  title,
  value,
  note,
  index,
}: {
  title: string;
  value: string;
  note: string;
  index: number;
}) {
  return (
    <section className="stat">
      <div className="stat-top">
        <span>{title}</span>
        <Icon index={index} size={18} />
      </div>
      <strong>{value}</strong>
      <p>{note}</p>
    </section>
  );
}
function SentimentChart({ distribution }: { distribution: Distribution }) {
  let offset = 0;
  return (
    <div className="sentiment-chart">
      <div className="donut-wrap">
        <svg viewBox="0 0 140 140" aria-hidden="true">
          <circle
            cx="70"
            cy="70"
            r="53"
            fill="none"
            stroke="#edf0f6"
            strokeWidth="13"
          />
          {sentiments.map((s) => {
            const share = distribution.shares[s];
            const start = offset;
            offset += share;
            return (
              <circle
                key={s}
                cx="70"
                cy="70"
                r="53"
                fill="none"
                stroke={colors[s]}
                strokeWidth="13"
                pathLength="100"
                strokeDasharray={`${share * 100} ${100 - share * 100}`}
                strokeDashoffset={-start * 100}
                transform="rotate(-90 70 70)"
              />
            );
          })}
        </svg>
        <div>
          <strong>{distribution.denominator.toLocaleString("en-IN")}</strong>
          <small>text labels</small>
        </div>
      </div>
      <dl className="legend">
        {sentiments.map((s) => (
          <div key={s}>
            <dt>
              <i style={{ background: colors[s] }} />
              {human(s)}
            </dt>
            <dd>
              {distribution.counts[s]}{" "}
              <span>{pct(distribution.shares[s])}</span>
            </dd>
          </div>
        ))}
      </dl>
    </div>
  );
}
function ComparisonNote({ analytics }: { analytics: Analytics }) {
  const c = analytics.comparison;
  return (
    <div className="context-note">
      <strong>
        {c.status === "UNAVAILABLE"
          ? "Comparison unavailable"
          : "Compared with the previous week"}
      </strong>
      <p>
        {c.status === "UNAVAILABLE"
          ? c.reasons
              .map((reason) =>
                reason.startsWith("SOURCE_WEEK_EMPTY")
                  ? "A store has no reviews in one of the weeks."
                  : reason === "PREVIOUS_WEEK_MISSING"
                    ? "No saved preceding-week analysis is available."
                    : reason.startsWith("LOW_SAMPLE")
                      ? "The sample is below the minimum of 20 reviews per store/week."
                      : human(reason),
              )
              .join(" ")
          : "Theme and sentiment changes use the immediately preceding week. See Methodology for how comparisons are calculated."}
      </p>
    </div>
  );
}

export default function Dashboard({
  data,
  apiConnected = false,
  ownerMode = false,
  deliveries = null,
  initialWeek,
  initialPage = "Overview",
}: {
  data: DashboardData;
  apiConnected?: boolean;
  ownerMode?: boolean;
  deliveries?: DeliveryHistory | null;
  initialWeek?: string;
  initialPage?: Page;
}) {
  const [page, setPage] = useState<Page>(initialPage);
  const [weekId, setWeekId] = useState(initialWeek ?? data.latest_week);
  const [evidenceSentiment, setEvidenceSentiment] = useState<Sentiment | "all">(
    "all",
  );
  const [evidence, setEvidence] = useState<{
    title: string;
    records: Evidence[];
  } | null>(null);
  const [search, setSearch] = useState("");
  const [visible, setVisible] = useState(30);
  const [recipients, setRecipients] = useState<string[]>([]);
  const [email, setEmail] = useState("");
  const [error, setError] = useState("");
  const [review, setReview] = useState(false);
  const dialog = useRef<HTMLDialogElement>(null);
  const reviewDialog = useRef<HTMLDialogElement>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  const week = data.weeks.find((w) => w.week === weekId)!;
  const analytics = week.analytics.google_play;
  const metrics = analytics.metrics;
  const total = metrics.theme_metrics.eligible;
  const scopedEvidence = week.evidence.filter((e) => e.store === "google_play");
  const available = total > 0;
  const effect = (name: string) =>
    (week.run?.effects ?? []).filter((e) => e.name === name);
  const sent = effect("Gmail send").some((e) => e.state === "CONFIRMED");

  useEffect(() => {
    if (evidence && !dialog.current?.open) dialog.current?.showModal();
    else if (!evidence) dialog.current?.close();
  }, [evidence]);
  useEffect(() => {
    if (review && !reviewDialog.current?.open)
      reviewDialog.current?.showModal();
    else if (!review) reviewDialog.current?.close();
  }, [review]);
  const navigate = (next: Page) => {
    if (!ownerMode && ["Run history", "Settings"].includes(next)) return;
    setPage(next);
    requestAnimationFrame(() => heading.current?.focus());
  };
  const showEvidence = (
    title: string,
    records: Evidence[],
    sentiment: Sentiment | "all" = "all",
  ) => {
    setEvidenceSentiment(sentiment);
    setSearch("");
    setVisible(30);
    setEvidence({ title, records });
  };
  const refsEvidence = (title: string, refs: string[]) =>
    showEvidence(
      title,
      week.evidence.filter((e) => refs.includes(e.id)),
    );
  const download = () => {
    const url = URL.createObjectURL(
      new Blob([week.markdown], { type: "text/markdown;charset=utf-8" }),
    );
    const a = document.createElement("a");
    a.href = url;
    a.download = `groww-pulse-${week.week}.md`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };
  const themeSentiments = (themeId: string, name: string) => {
    const distribution = metrics.sentiment_by_theme[themeId];
    return (
      <div
        className="theme-sentiment-chips"
        aria-label={`${name} sentiment breakdown`}
      >
        {sentiments.map((sentiment) => (
          <button
            key={sentiment}
            aria-label={`${name}: ${sentiment} reviews (${distribution.counts[sentiment]})`}
            onClick={() =>
              showEvidence(
                name,
                scopedEvidence.filter((e) => e.theme === themeId),
                sentiment,
              )
            }
          >
            <i style={{ background: colors[sentiment] }} aria-hidden="true" />
            <span>{human(sentiment)}</span>
            <strong>{distribution.counts[sentiment]}</strong>
          </button>
        ))}
      </div>
    );
  };
  const themeRows = () => (
    <div className="theme-bars">
      {metrics.theme_metrics.themes.map((theme, i) => (
        <div className="theme-row" key={theme.theme_id}>
          <button
            className="theme-main"
            onClick={() =>
              showEvidence(
                theme.name,
                scopedEvidence.filter((e) => e.theme === theme.theme_id),
              )
            }
          >
            <div className="theme-row-heading">
              <span>
                <small className="rank">0{i + 1}</small>
                {shortThemes[theme.theme_id] ?? theme.name}
              </span>
              <strong>
                {theme.count} <small>{pct(theme.share_of_eligible)}</small>
              </strong>
            </div>
            <div className="bar-track">
              <div
                style={{
                  width: pct(theme.share_of_eligible),
                  background: i === 0 ? "var(--primary)" : "#a79af1",
                }}
              />
            </div>
          </button>
          {themeSentiments(theme.theme_id, theme.name)}
        </div>
      ))}
    </div>
  );
  const actions = () => (
    <div className="action-list">
      {week.pulse.actions.map((action, i) => (
        <button
          key={action.text}
          onClick={() =>
            refsEvidence(
              `Action ${i + 1} · supporting evidence`,
              action.evidence_refs,
            )
          }
        >
          <span className="action-number">{i + 1}</span>
          <div>
            <p>{action.text}</p>
            <small>
              Proposal · {action.evidence_refs.length} supporting review
              {action.evidence_refs.length === 1 ? "" : "s"}
            </small>
          </div>
          <span aria-hidden="true">↗</span>
        </button>
      ))}
    </div>
  );
  const groups = (items: Group[], positive: boolean) =>
    items.length ? (
      <div className="group-list">
        {[...items]
          .sort((a, b) => b.count - a.count)
          .map((group) => (
            <article key={group.id}>
              <div className="group-top">
                <h3>{group.name}</h3>
                <strong>
                  {group.count}
                  <small>reviews</small>
                </strong>
              </div>
              <div className="group-meta">
                <Badge tone={positive && group.recurring ? "success" : "soft"}>
                  {positive
                    ? group.recurring
                      ? "Recurring praise"
                      : "Single mention"
                    : "Candidate request"}
                </Badge>
                <span>
                  {total ? pct(group.count / total) : "—"} of {total} reviews
                </span>
              </div>
              <p>{group.hypothesis}</p>
              <button
                className="text-button"
                onClick={() => refsEvidence(group.name, group.refs)}
              >
                Inspect {group.refs.length} review
                {group.refs.length === 1 ? "" : "s"}{" "}
                <span aria-hidden="true">→</span>
              </button>
            </article>
          ))}
      </div>
    ) : (
      <Empty>
        No supported {positive ? "positive-experience" : "request"} groups in
        this source sample.
      </Empty>
    );
  const filtered =
    evidence?.records.filter(
      (e) =>
        (evidenceSentiment === "all" || e.sentiment === evidenceSentiment) &&
        `${e.title} ${e.text} ${e.id}`
          .toLowerCase()
          .includes(search.toLowerCase()),
    ) ?? [];

  const addRecipient = (event: React.FormEvent) => {
    event.preventDefault();
    const address = email.trim().toLowerCase();
    if (
      !/^[^\s@,;]+@[^\s@,;]+\.[^\s@,;]+$/.test(address) ||
      address.length > 254
    )
      return setError("Enter a valid email address.");
    if (recipients.includes(address))
      return setError("This recipient is already on the list.");
    if (recipients.length >= 5)
      return setError("You can add at most five recipients.");
    setRecipients([...recipients, address]);
    setEmail("");
    setError("");
  };

  return (
    <div className="app-shell">
      <a className="skip-link" href="#main">
        Skip to content
      </a>
      <aside className="sidebar">
        <div className="brand">
          <span className="brand-mark">
            m<span>3</span>
          </span>
          <div>
            Review Pulse<small>GROWW / WEEKLY INTELLIGENCE</small>
          </div>
        </div>
        <div className="nav-label">WORKSPACE</div>
        <nav aria-label="Main navigation">
          {pages.map((item, i) =>
            !ownerMode && ["Run history", "Settings"].includes(item) ? null : (
              <button
                key={item}
                className={page === item ? "active" : ""}
                aria-current={page === item ? "page" : undefined}
                onClick={() => navigate(item)}
              >
                <Icon index={i} />
                <span>{item}</span>
                {item === "Weekly pulse" && (
                  <span className="nav-count">{data.weeks.length}</span>
                )}
              </button>
            ),
          )}
        </nav>
        <div className="sidebar-bottom">
          <div>
            <span className="status-dot" />
            Review workspace
          </div>
          <p>Saved evidence. Clear decisions.</p>
          <small>By Priyank Agrawal</small>
        </div>
      </aside>
      <div className="workspace">
        <header className="topbar">
          <span>
            Groww <span className="slash">/</span> Review intelligence
          </span>
          <Badge>Weekly insights</Badge>
          {ownerMode && (
            <button
              className="text-button"
              onClick={() => signOut({ callbackUrl: "/" })}
            >
              Sign out
            </button>
          )}
          {!ownerMode && (
            <a className="text-button" href="/admin">
              Owner sign-in
            </a>
          )}
          {ownerMode && (
            <a className="text-button" href="/">
              Public reports
            </a>
          )}
          <span className="avatar" aria-label="Project owner">
            P
          </span>
        </header>
        <main id="main" className="content">
          <div className="page-heading">
            <div>
              <span className="eyebrow">YOUR WEEK IN REVIEW</span>
              <h1 tabIndex={-1} ref={heading}>
                {page}
              </h1>
              <p>
                {page === "Overview"
                  ? "See the signal. Understand the story. Decide what’s next."
                  : page === "Weekly pulse"
                    ? "One concise report, grounded in what users actually said."
                    : page === "Trends"
                      ? "Understand how feedback changes from week to week."
                      : page === "Product insights"
                        ? "Turn review evidence into questions worth investigating."
                        : page === "Run history"
                          ? "Inspect the selected report’s source run and recorded outcomes."
                          : page === "Methodology"
                            ? "How we turn review evidence into useful product insight."
                            : "Prepare a reviewed delivery without losing sight of the evidence."}
              </p>
            </div>
            <label className="week-picker">
              Reporting week
              <select
                value={weekId}
                onChange={(e) => {
                  setWeekId(e.target.value);
                  setEvidence(null);
                  setReview(false);
                }}
              >
                {[...data.weeks].reverse().map((w) => (
                  <option key={w.week} value={w.week}>
                    {w.week} · {period(w)}
                  </option>
                ))}
              </select>
            </label>
          </div>
          {(["Overview", "Trends", "Product insights"] as Page[]).includes(
            page,
          ) && (
            <div className="filter-row">
              <span>
                {total.toLocaleString("en-IN")} eligible Google Play reviews{" "}
                <span className="divider">·</span> {period(week)}
              </span>
            </div>
          )}

          {page === "Overview" && (
            <>
              <section className="overview-intro">
                <div>
                  <span className="eyebrow">
                    GROWW WEEKLY PULSE / {week.week}
                  </span>
                  <h2>
                    Feedback with a<br />
                    <em>clearer perspective.</em>
                  </h2>
                  <p>
                    Your weekly themes, valued experiences, and next steps —
                    with evidence a click away.
                  </p>
                  <button
                    className="primary"
                    onClick={() => navigate("Weekly pulse")}
                  >
                    Read weekly pulse <span aria-hidden="true">→</span>
                  </button>
                </div>
                <div className="intro-detail">
                  <Badge tone="success">Your weekly briefing</Badge>
                  <div className="mini-line">
                    <span /> <span /> <span />
                  </div>
                  <strong>
                    Understand what matters.
                    <br />
                    Know where to focus next.
                  </strong>
                  <p>{period(week)}</p>
                </div>
              </section>
              {!available ? (
                <Empty>
                  No Google Play reviews are available for this week. Choose
                  another reporting week.
                </Empty>
              ) : (
                <>
                  <div className="stats-grid">
                    <Stat
                      title="Reviews analyzed"
                      value={`${metrics.theme_metrics.processed}`}
                      note={`of ${total} eligible Google Play reviews`}
                      index={1}
                    />
                    <Stat
                      title="Key themes"
                      value={`${metrics.theme_metrics.themes.filter((t) => t.count > 0).length}`}
                      note="Explore the topics shaping this week’s feedback"
                      index={0}
                    />
                    <Stat
                      title="Positive feedback"
                      value={pct(metrics.sentiment.shares.positive)}
                      note={`${metrics.sentiment.counts.positive} reviews expressing a positive experience`}
                      index={3}
                    />
                    <Stat
                      title="Feature requests"
                      value={`${analytics.feedback.feature_request ?? 0}`}
                      note="Reviews suggesting new or improved features"
                      index={2}
                    />
                  </div>
                  <div className="grid-main">
                    <Panel
                      title="What users are talking about"
                      subtitle={`Theme share of all ${total} eligible Google Play reviews · click a sentiment to inspect`}
                      action={
                        <button
                          className="text-button"
                          onClick={() => navigate("Trends")}
                        >
                          See trends →
                        </button>
                      }
                    >
                      {themeRows()}
                      <p className="footnote">
                        Select a theme or sentiment to explore the reviews
                        behind it.
                      </p>
                    </Panel>
                    <Panel
                      title="The sentiment picture"
                      subtitle="Conservative labels from review text"
                    >
                      <SentimentChart distribution={metrics.sentiment} />
                      <p className="footnote">
                        Explore how users describe their experience across all
                        five sentiment categories.
                      </p>
                    </Panel>
                  </div>
                </>
              )}
              <div className="grid-main">
                <Panel
                  title="Where to focus next"
                  subtitle="Recommended next steps, with supporting reviews"
                >
                  {actions()}
                </Panel>
                <Panel
                  title="What’s working well"
                  className="warm-panel"
                  subtitle="Preserve the experiences users value"
                >
                  <span className="positive-symbol" aria-hidden="true">
                    ✧
                  </span>
                  <p className="working-well">{week.pulse.working_well}</p>
                  {week.pulse.quotes
                    .filter((q) => q.polarity === "positive")
                    .map((q) => (
                      <button
                        className="quote-button"
                        key={q.review_ref}
                        onClick={() =>
                          refsEvidence("Positive pulse evidence", [
                            `${q.store}:${q.review_ref}`,
                          ])
                        }
                      >
                        “{q.quote}”
                        <small>Anonymous review · inspect source ↗</small>
                      </button>
                    ))}
                  <button
                    className="text-button"
                    onClick={() => navigate("Product insights")}
                  >
                    Explore valued experiences →
                  </button>
                </Panel>
              </div>
            </>
          )}

          {page === "Weekly pulse" && (
            <div className="pulse-layout">
              <section className="panel canonical-pulse">
                <div className="pulse-title">
                  <span className="eyebrow">GROWW / WEEKLY REVIEW PULSE</span>
                  <Badge>{week.word_count} / 250 words</Badge>
                </div>
                <h2>{period(week)}</h2>
                <p className="pulse-coverage">
                  Analyzed: {week.pulse.processed_reviews}/
                  {week.pulse.eligible_reviews} reviews.{" "}
                  {week.pulse.coverage_note}
                </p>

                <h3>Top themes</h3>
                {week.pulse.themes.map((t) => (
                  <div className="pulse-theme" key={t.theme_id}>
                    <span>{t.name}</span>
                    <strong>
                      {t.count} <small>({pct(t.share)})</small>
                    </strong>
                  </div>
                ))}
                <h3>What’s working well</h3>
                <p>{week.pulse.working_well}</p>
                <h3>Review evidence</h3>
                {week.pulse.quotes.map((q, i) => (
                  <button
                    key={q.review_ref}
                    className="pulse-quote"
                    aria-label={`Inspect pulse quote ${i + 1}: ${q.quote}`}
                    onClick={() =>
                      refsEvidence(`Pulse quote ${i + 1}`, [
                        `${q.store}:${q.review_ref}`,
                      ])
                    }
                  >
                    <span>[{i + 1}]</span>
                    <span className="quote-text">“{q.quote}”</span>
                    <span aria-hidden="true">↗</span>
                  </button>
                ))}
                <h3>Next actions</h3>
                <ol className="pulse-actions">
                  {week.pulse.actions.map((a) => (
                    <li key={a.text}>
                      <button
                        onClick={() =>
                          refsEvidence("Action evidence", a.evidence_refs)
                        }
                      >
                        {a.text}
                      </button>
                    </li>
                  ))}
                </ol>
                {week.pulse.trend_note && <p>{week.pulse.trend_note}</p>}
                {week.pulse.shortages.map((s) => (
                  <p key={s}>{s}</p>
                ))}
                <p className="footnote">
                  Actions are proposals. Click a quote or action to inspect its
                  anonymous source.
                </p>
              </section>
              <div className="pulse-aside">
                <Panel title="Report tools">
                  <button className="primary full" onClick={download}>
                    Download Markdown ↓
                  </button>
                  <p className="footnote">
                    The original selected report, without analytics or UI
                    annotations.
                  </p>
                  <button
                    className="secondary full"
                    onClick={() =>
                      showEvidence(
                        "All pulse evidence",
                        week.evidence.filter((e) =>
                          [
                            ...week.pulse.quotes.map(
                              (q) => `${q.store}:${q.review_ref}`,
                            ),
                            ...week.pulse.actions.flatMap(
                              (a) => a.evidence_refs,
                            ),
                          ].includes(e.id),
                        ),
                      )
                    }
                  >
                    Inspect report evidence
                  </button>
                </Panel>
                <Panel title="Share this report">
                  <a className="text-button" href={`/reports/${week.week}`}>
                    Open report permalink ↗
                  </a>
                  <ReportEmail
                    key={week.week + week.report_version}
                    week={week.week}
                    version={week.report_version ?? ""}
                  />
                </Panel>
                {ownerMode && (
                  <>
                    <Panel title="Publication & delivery">
                      <dl className="status-list">
                        <div>
                          <dt>Report validation</dt>
                          <dd>
                            <Badge tone="success">Saved validated report</Badge>
                          </dd>
                        </div>

                        <div>
                          <dt>Google Doc</dt>
                          <dd>
                            {week.run!.document_url ? (
                              <a
                                href={week.run!.document_url}
                                target="_blank"
                                rel="noreferrer"
                                className="text-button"
                              >
                                Open verified Doc ↗
                              </a>
                            ) : (
                              "No body-verified weekly checkpoint"
                            )}
                          </dd>
                        </div>
                        <div>
                          <dt>Email</dt>
                          <dd>
                            <Badge tone={sent ? "success" : "soft"}>
                              {sent
                                ? "Saved-draft send confirmed"
                                : "No send recorded"}
                            </Badge>
                          </dd>
                        </div>
                      </dl>
                    </Panel>
                    <button
                      className="secondary full"
                      onClick={() => navigate("Settings")}
                    >
                      Review delivery settings →
                    </button>
                  </>
                )}
              </div>
            </div>
          )}

          {page === "Trends" && (
            <>
              <ComparisonNote analytics={analytics} />
              {!available ? (
                <Empty>
                  No Google Play reviews were imported for this week. Missing
                  coverage cannot establish a trend.
                </Empty>
              ) : (
                <>
                  <Panel
                    title="Theme share, week over week"
                    subtitle={`Current: ${week.week} · denominator: ${total} eligible Google Play reviews`}
                  >
                    <div
                      className="table-wrap"
                      tabIndex={0}
                      role="region"
                      aria-label="Scrollable analytics table"
                    >
                      <table>
                        <thead>
                          <tr>
                            <th>Theme</th>
                            <th>Current sample</th>
                            <th>Share</th>
                            <th>Previous sample</th>
                            <th>Change</th>
                            <th>
                              <span className="sr-only">Evidence</span>
                            </th>
                          </tr>
                        </thead>
                        <tbody>
                          {metrics.theme_metrics.themes.map((t) => {
                            const change =
                              analytics.comparison.theme_changes?.find(
                                (c) => c.theme_id === t.theme_id,
                              );
                            return (
                              <tr key={t.theme_id}>
                                <th scope="row">{t.name}</th>
                                <td>
                                  {t.count} / {total}
                                </td>
                                <td>{pct(t.share_of_eligible)}</td>
                                <td>
                                  {change
                                    ? `${change.previous_count} / ${change.previous_denominator}`
                                    : "Unavailable"}
                                </td>
                                <td>
                                  {change ? (
                                    <Badge>
                                      {pp(change.percentage_point_change)}
                                    </Badge>
                                  ) : (
                                    "—"
                                  )}
                                </td>
                                <td>
                                  <button
                                    className="text-button"
                                    onClick={() =>
                                      showEvidence(
                                        t.name,
                                        scopedEvidence.filter(
                                          (e) => e.theme === t.theme_id,
                                        ),
                                      )
                                    }
                                  >
                                    Evidence ↗
                                  </button>
                                </td>
                              </tr>
                            );
                          })}
                        </tbody>
                      </table>
                    </div>
                    <p className="footnote">
                      pp = percentage points. Theme shares use all eligible
                      reviews in each week.
                    </p>
                  </Panel>
                  <div className="equal-grid">
                    <Panel
                      title="Product sentiment"
                      subtitle={`Text labels · ${total} reviews`}
                    >
                      <SentimentChart distribution={metrics.sentiment} />
                      <div
                        className="table-wrap"
                        tabIndex={0}
                        role="region"
                        aria-label="Scrollable analytics table"
                      >
                        <table>
                          <thead>
                            <tr>
                              <th>Sentiment</th>
                              <th>Current</th>
                              <th>Previous</th>
                              <th>Change</th>
                            </tr>
                          </thead>
                          <tbody>
                            {sentiments.map((s) => {
                              const change =
                                analytics.comparison.sentiment_changes?.find(
                                  (c) => c.sentiment === s,
                                );
                              return (
                                <tr key={s}>
                                  <th scope="row">{human(s)}</th>
                                  <td>
                                    {metrics.sentiment.counts[s]} / {total}
                                  </td>
                                  <td>
                                    {change
                                      ? `${change.previous_count} / ${analytics.comparison.previous?.sentiment.denominator}`
                                      : "—"}
                                  </td>
                                  <td>
                                    {change
                                      ? pp(change.percentage_point_change)
                                      : "—"}
                                  </td>
                                </tr>
                              );
                            })}
                          </tbody>
                        </table>
                      </div>
                    </Panel>
                    <Panel
                      title="Sentiment within each theme"
                      subtitle="Each theme uses its own denominator"
                    >
                      <div className="theme-sentiment">
                        {metrics.theme_metrics.themes.map((t) => {
                          const d = metrics.sentiment_by_theme[t.theme_id];
                          const c =
                            analytics.comparison.sentiment_changes_by_theme?.[
                              t.theme_id
                            ];
                          return (
                            <div key={t.theme_id}>
                              <h3>{shortThemes[t.theme_id] ?? t.name}</h3>
                              <div className="stacked-bar" aria-hidden="true">
                                {sentiments.map((s) => (
                                  <span
                                    key={s}
                                    style={{
                                      width: pct(d.shares[s]),
                                      background: colors[s],
                                    }}
                                  />
                                ))}
                              </div>
                              <p>
                                {d.denominator} reviews · {d.counts.negative}{" "}
                                negative · {d.counts.uncertain} uncertain
                              </p>
                              {themeSentiments(t.theme_id, t.name)}
                              <small>
                                {c?.status === "AVAILABLE_WITH_CAVEATS"
                                  ? `Negative share: ${pp(c.changes?.find((v) => v.sentiment === "negative")?.percentage_point_change ?? 0)} vs previous week`
                                  : "Comparison unavailable: insufficient or missing prior theme sample"}
                              </small>
                              <details>
                                <summary>All five sentiment counts</summary>
                                <dl className="legend">
                                  {sentiments.map((s) => (
                                    <div key={s}>
                                      <dt>{human(s)}</dt>
                                      <dd>
                                        {d.counts[s]} / {d.denominator} ·{" "}
                                        {pct(d.shares[s])}
                                      </dd>
                                    </div>
                                  ))}
                                </dl>
                              </details>
                            </div>
                          );
                        })}
                      </div>
                    </Panel>
                  </div>
                </>
              )}
            </>
          )}

          {page === "Product insights" && (
            <>
              {!available ? (
                <Empty>
                  No Google Play reviews are available for this week. Choose
                  another reporting week to inspect product evidence.
                </Empty>
              ) : (
                <>
                  <div className="insight-note">
                    <strong>
                      Opportunities to investigate, grounded in reviews.
                    </strong>
                    <p>
                      Explore requests, valued experiences, and the journeys
                      behind them to identify your next product question.
                    </p>
                  </div>
                  <div className="equal-grid">
                    <Panel
                      title="Feature requests"
                      subtitle={`${analytics.requests.length} supported groups · ${analytics.ungrouped_requests} ungrouped explicit requests`}
                    >
                      {groups(analytics.requests, false)}
                      {analytics.ungrouped_requests > 0 && (
                        <button
                          className="text-button"
                          onClick={() =>
                            showEvidence(
                              "Explicit request evidence",
                              scopedEvidence.filter((e) =>
                                e.feedback.includes("feature_request"),
                              ),
                            )
                          }
                        >
                          Inspect all explicit request feedback →
                        </button>
                      )}
                    </Panel>
                    <Panel
                      title="Valued experiences"
                      subtitle="Recurring means at least two distinct current-week reviews"
                    >
                      {groups(analytics.experiences, true)}
                    </Panel>
                  </div>
                  <div className="equal-grid">
                    <Panel
                      title="Where feedback happens"
                      subtitle="Journey stages are separate from themes"
                    >
                      <div className="count-list">
                        {Object.entries(analytics.journeys)
                          .sort((a, b) => b[1] - a[1])
                          .map(([name, count]) => (
                            <button
                              key={name}
                              onClick={() =>
                                showEvidence(
                                  `${human(name)} journey`,
                                  scopedEvidence.filter(
                                    (e) => e.journey === name,
                                  ),
                                )
                              }
                            >
                              <span>{human(name)}</span>
                              <strong>
                                {count} <small>{pct(count / total)}</small>
                              </strong>
                            </button>
                          ))}
                      </div>
                      <p className="footnote">
                        Generic feedback is not forced into a journey. Unknown
                        stays visible.
                      </p>
                    </Panel>
                    <Panel
                      title="Feedback types"
                      subtitle="Labels overlap; counts can exceed the sample size"
                    >
                      <div className="count-list">
                        {Object.entries(analytics.feedback)
                          .sort((a, b) => b[1] - a[1])
                          .map(([name, count]) => (
                            <button
                              key={name}
                              onClick={() =>
                                showEvidence(
                                  `${human(name)} feedback`,
                                  scopedEvidence.filter((e) =>
                                    e.feedback.includes(name),
                                  ),
                                )
                              }
                            >
                              <span>{human(name)}</span>
                              <strong>
                                {count} <small>{pct(count / total)}</small>
                              </strong>
                            </button>
                          ))}
                      </div>
                    </Panel>
                  </div>
                </>
              )}
            </>
          )}

          {ownerMode && page === "Run history" && (
            <>
              <Panel
                title="Saved weekly report history"
                subtitle="Select a report to inspect its source execution"
              >
                <div
                  className="table-wrap"
                  tabIndex={0}
                  role="region"
                  aria-label="Saved report history"
                >
                  <table>
                    <thead>
                      <tr>
                        <th>Week</th>
                        <th>Source run</th>
                        <th>Created</th>
                        <th>Recorded status</th>
                      </tr>
                    </thead>
                    <tbody>
                      {[...data.weeks].reverse().map((w) => (
                        <tr key={w.week}>
                          <th scope="row">
                            <button
                              className="text-button"
                              aria-label={`Inspect ${w.week} run`}
                              onClick={() => setWeekId(w.week)}
                            >
                              {w.week}
                              {w.week === weekId ? " · selected" : ""}
                            </button>
                          </th>
                          <td>{w.run!.id.slice(0, 12)}…</td>
                          <td>{date(w.run!.created_at)}</td>
                          <td>{human(w.run!.status)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </Panel>
              <Panel
                title="Selected report source run"
                subtitle={`Created ${date(week.run!.created_at)} · execution ${week.run!.id}`}
                action={<Badge>{human(week.run!.status)}</Badge>}
              >
                <div className="stage-list">
                  {week.run!.stages.length ? (
                    week.run!.stages.map((s) => (
                      <div key={s.name}>
                        <span className="stage-dot" />
                        <div>
                          <h3>{human(s.name)}</h3>
                          <p>{human(s.status)}</p>
                        </div>
                        <strong>
                          {s.seconds.toFixed(2)}
                          <small> seconds</small>
                        </strong>
                      </div>
                    ))
                  ) : (
                    <Empty>No stage records for this execution.</Empty>
                  )}
                </div>
              </Panel>
              <Panel
                title="Recorded external outcomes"
                subtitle="Durable checkpoints for the selected report key"
              >
                <div className="effect-grid">
                  {["Google Doc", "Gmail draft", "Gmail send"].map((name) => (
                    <article key={name}>
                      <Icon index={name === "Google Doc" ? 1 : 4} />
                      <h3>{name}</h3>
                      {effect(name).length ? (
                        effect(name).map((e, i) => (
                          <p key={i}>
                            <Badge
                              tone={
                                e.state === "CONFIRMED"
                                  ? "success"
                                  : e.state === "UNKNOWN"
                                    ? "warning"
                                    : "soft"
                              }
                            >
                              {human(e.state)}
                            </Badge>
                            {e.body_verified && (
                              <small>Exact body verified</small>
                            )}
                          </p>
                        ))
                      ) : (
                        <p>No checkpoint recorded</p>
                      )}
                    </article>
                  ))}
                </div>
              </Panel>
            </>
          )}

          {ownerMode && page === "Settings" && (
            <div className="equal-grid">
              <Panel
                title="Visitor email delivery"
                subtitle="Shared allowance: three emails per India-calendar day"
              >
                {!deliveries ? (
                  <p>Delivery records are temporarily unavailable.</p>
                ) : !deliveries.enabled ? (
                  <p>Visitor email delivery is disabled.</p>
                ) : deliveries.items.length === 0 ? (
                  <p>No visitor requests recorded.</p>
                ) : (
                  <div className="table-wrap">
                    <table>
                      <thead>
                        <tr>
                          <th>India day</th>
                          <th>Report</th>
                          <th>State</th>
                        </tr>
                      </thead>
                      <tbody>
                        {deliveries.items.map((item) => (
                          <tr key={item.id}>
                            <td>{item.day}</td>
                            <td>{item.week}</td>
                            <td>{human(item.state)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
                <p className="footnote">
                  Unknown outcomes remain reserved until reconciled. This view
                  does not resend email.
                </p>
              </Panel>
              <Panel
                title="Recipients"
                subtitle="One to five distinct email addresses"
              >
                <div className="recipient-chips">
                  {recipients.map((address) => (
                    <span key={address}>
                      {address}
                      <button
                        aria-label={`Remove ${address}`}
                        onClick={() => {
                          setRecipients(
                            recipients.filter((r) => r !== address),
                          );
                          setError("");
                        }}
                      >
                        ×
                      </button>
                    </span>
                  ))}
                </div>
                <form noValidate onSubmit={addRecipient}>
                  <label className="form-label" htmlFor="recipient">
                    Recipient email
                  </label>
                  <div className="recipient-input">
                    <input
                      id="recipient"
                      type="email"
                      autoComplete="off"
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      placeholder="Enter an email address"
                      aria-invalid={!!error}
                      aria-describedby="recipient-error recipient-help"
                    />
                    <button className="secondary" type="submit">
                      Add
                    </button>
                  </div>
                  <p id="recipient-error" className="form-error" role="alert">
                    {error}
                  </p>
                </form>
                <p id="recipient-help" className="footnote">
                  {recipients.length}/5 recipients · this list resets when you
                  reload.
                </p>
                <button
                  className="primary"
                  disabled={!recipients.length}
                  onClick={() => setReview(true)}
                >
                  Review delivery preview →
                </button>
                <p className="footnote">
                  Review the exact report and recipient list. No draft or email
                  is created.
                </p>
              </Panel>
              <Panel title="Workspace & connections">
                <dl className="status-list">
                  <div>
                    <dt>Reporting timezone</dt>
                    <dd>Asia/Kolkata · Monday–Sunday</dd>
                  </div>
                  <div>
                    <dt>Data mode</dt>
                    <dd>
                      <span>Saved weekly reports</span>
                    </dd>
                  </div>
                  <div>
                    <dt>Snapshot refreshed</dt>
                    <dd>
                      {new Intl.DateTimeFormat("en-IN", {
                        dateStyle: "medium",
                        timeStyle: "short",
                        timeZone: "Asia/Kolkata",
                      }).format(new Date(data.generated_at))}{" "}
                      IST
                    </dd>
                  </div>
                  <div>
                    <dt>Application API</dt>
                    <dd>
                      <span>
                        {apiConnected ? "Connected" : "Not connected"}
                      </span>
                    </dd>
                  </div>
                  <div>
                    <dt>Google Workspace MCP</dt>
                    <dd>
                      Existing backend connector; live status not checked by
                      this UI
                    </dd>
                  </div>
                  <div>
                    <dt>Frontend delivery</dt>
                    <dd>
                      <span>Review-only workspace</span>
                    </dd>
                  </div>
                </dl>
              </Panel>
            </div>
          )}
          {page === "Methodology" && (
            <>
              <Panel
                title="How the weekly pulse is built"
                subtitle="From public review feedback to a concise, traceable briefing"
              >
                <div className="method-steps">
                  <article>
                    <h3>1. Collect and prepare</h3>
                    <p>
                      Import the saved Google Play review sample, remove
                      identifying reviewer details, and select a completed
                      Monday–Sunday week in Asia/Kolkata.
                    </p>
                  </article>
                  <article>
                    <h3>2. Organize the feedback</h3>
                    <p>
                      Group specific feedback into up to five themes. Label
                      sentiment independently as positive, negative, neutral,
                      mixed or uncertain; a theme can contain every sentiment.
                    </p>
                  </article>
                  <article>
                    <h3>3. Follow the evidence</h3>
                    <p>
                      Connect themes, requests and recommendations to anonymous
                      review references. Quotes are checked against the original
                      source text, and the selected weekly pulse is validated
                      for content and its 250-word limit.
                    </p>
                  </article>
                  <article>
                    <h3>4. Compare and review</h3>
                    <p>
                      Calculate counts, shares and percentage-point changes in
                      code. Use the previous week when its source, taxonomy and
                      sample meet the comparison rules.
                    </p>
                  </article>
                </div>
              </Panel>
              <div className="equal-grid">
                <Panel
                  title="Coverage & interpretation"
                  subtitle={`${week.week} · Google Play review sample`}
                >
                  <dl className="status-list">
                    <div>
                      <dt>Reviews processed</dt>
                      <dd>
                        {metrics.theme_metrics.processed} of {total} eligible
                        reviews
                      </dd>
                    </div>
                    <div>
                      <dt>Specific theme coverage</dt>
                      <dd>
                        {metrics.theme_metrics.outcomes.classified ?? 0} /{" "}
                        {total} reviews (
                        {pct(metrics.theme_metrics.topic_coverage)}) contain
                        feedback assigned to a specific theme. This measures
                        topic specificity, not analysis completion or
                        confidence.
                      </dd>
                    </div>
                    <div>
                      <dt>Other feedback</dt>
                      <dd>
                        Short or generic feedback can inform sentiment without
                        supporting a specific theme or action. Generic,
                        unassigned and uncertain reviews remain in the relevant
                        denominators.
                      </dd>
                    </div>
                    <div>
                      <dt>Source limitations</dt>
                      <dd>
                        {week.pulse.coverage_note} These reviews describe the
                        imported sample, not all Groww users. Historical reports
                        retain their original source scope.
                      </dd>
                    </div>
                    <div>
                      <dt>Sentiment and ratings</dt>
                      <dd>
                        Sentiment comes from review text; star ratings are a
                        separate signal. Conservative labels retain uncertainty
                        and have limited language coverage. Independent semantic
                        quality acceptance is pending.
                      </dd>
                    </div>
                  </dl>
                </Panel>
                <Panel title="Limitations & workspace status">
                  <dl className="status-list">
                    <div>
                      <dt>Weekly comparisons</dt>
                      <dd>
                        W48 was collected before week end, and analysis
                        provenance differs between W48 and W49. Available
                        comparisons are descriptive and provisional. Missing or
                        insufficient prior-week data produces an unavailable
                        comparison, not a zero change.
                      </dd>
                    </div>
                    <div>
                      <dt>Recommendations</dt>
                      <dd>
                        Actions and request groups are proposals for
                        investigation, not accepted roadmap work. Reviews do not
                        establish technical causes or measure conversion,
                        retention, revenue or testimonial permission.
                      </dd>
                    </div>
                    <div>
                      <dt>Publication and delivery</dt>
                      <dd>
                        Reports and analytics are publicly accessible. Visitors
                        can request an email of the displayed report when
                        delivery is available. The shared allowance is three
                        emails per India-calendar day; duplicate requests reuse
                        the same delivery record. Owner administration requires
                        Google sign-in. Scheduled analysis and owner
                        bulk-delivery controls remain separate workflows.
                      </dd>
                    </div>
                    <div>
                      <dt>External outcomes</dt>
                      <dd>
                        Recorded Doc verification does not establish access for
                        additional recipients. A saved-draft send checkpoint is
                        not proof of inbox delivery. Unknown writes require
                        reconciliation before retrying.
                      </dd>
                    </div>
                  </dl>
                </Panel>
              </div>
              <Panel title="About this project">
                <p className="method-copy">
                  M3 Review Pulse is a learning project by Priyank Agrawal,
                  exploring evidence-grounded AI analysis, reliable workflows,
                  and how review feedback can inform product decisions.
                </p>
              </Panel>
            </>
          )}
          <footer className="page-footer">
            <span>M3 · Evidence-backed review intelligence</span>
            <span>
              A learning project by Priyank Agrawal ·{" "}
              <button
                className="text-button"
                onClick={() => navigate("Methodology")}
              >
                Methodology & limitations
              </button>
            </span>
          </footer>
        </main>
      </div>

      <dialog
        ref={dialog}
        className="evidence-dialog"
        aria-labelledby="evidence-heading"
        onKeyDown={(e) => {
          if (e.key === "Escape") {
            e.preventDefault();
            setEvidence(null);
          }
        }}
        onClose={() => setEvidence(null)}
        onCancel={() => setEvidence(null)}
      >
        <div className="dialog-heading">
          <div>
            <span className="eyebrow">ANONYMOUS SOURCE EVIDENCE</span>
            <h2 id="evidence-heading">{evidence?.title}</h2>
          </div>
          <button
            className="close-button"
            aria-label="Close evidence"
            onClick={() => setEvidence(null)}
          >
            ×
          </button>
        </div>
        <label className="form-label" htmlFor="evidence-sentiment">
          Review sentiment
        </label>
        <select
          id="evidence-sentiment"
          value={evidenceSentiment}
          onChange={(e) => {
            setEvidenceSentiment(e.target.value as Sentiment | "all");
            setVisible(30);
          }}
        >
          <option value="all">
            All sentiments ({evidence?.records.length ?? 0})
          </option>
          {sentiments.map((sentiment) => (
            <option key={sentiment} value={sentiment}>
              {human(sentiment)} (
              {evidence?.records.filter((e) => e.sentiment === sentiment)
                .length ?? 0}
              )
            </option>
          ))}
        </select>
        <label className="form-label" htmlFor="evidence-search">
          Search within these reviews
        </label>
        <input
          id="evidence-search"
          type="search"
          value={search}
          onChange={(e) => {
            setSearch(e.target.value);
            setVisible(30);
          }}
          placeholder="Search review text or anonymous reference"
        />
        <p className="footnote" aria-live="polite">
          Showing {Math.min(visible, filtered.length)} of {filtered.length}{" "}
          matching reviews · {week.week}
        </p>
        <div className="evidence-list">
          {filtered.slice(0, visible).map((e) => (
            <article key={e.id}>
              <div className="evidence-meta">
                <Badge tone={e.sentiment === "positive" ? "success" : "soft"}>
                  {e.sentiment}
                </Badge>
                <span>
                  {scopeNames[e.store as Scope]} · {date(e.date)}
                  {e.rating !== null ? ` · ${e.rating}/5 stars` : ""}
                </span>
              </div>
              {e.title && <h3>{e.title}</h3>}
              <p className="evidence-text">{e.text}</p>
              {e.truncated && (
                <p className="footnote">
                  Source text exceeds the display limit; this is an excerpt.
                </p>
              )}
              <small className="evidence-ref">{e.id}</small>
              <p className="footnote">
                Theme:{" "}
                {e.theme
                  ? (shortThemes[e.theme] ?? human(e.theme))
                  : "Unassigned"}{" "}
                · Journey: {human(e.journey)}
              </p>
            </article>
          ))}
          {!filtered.length && <Empty>No matching source reviews.</Empty>}
          {filtered.length > visible && (
            <button
              className="secondary"
              onClick={() => setVisible(visible + 30)}
            >
              Show 30 more reviews
            </button>
          )}
        </div>
      </dialog>
      {ownerMode && (
        <dialog
          ref={reviewDialog}
          className="review-dialog"
          aria-labelledby="review-heading"
          onClose={() => setReview(false)}
          onCancel={() => setReview(false)}
        >
          <div className="dialog-heading">
            <div>
              <span className="eyebrow">REVIEW REPORT & RECIPIENTS</span>
              <h2 id="review-heading">Delivery preview</h2>
            </div>
            <button
              className="close-button"
              aria-label="Close delivery preview"
              onClick={() => setReview(false)}
            >
              ×
            </button>
          </div>
          <dl className="status-list">
            <div>
              <dt>Reporting week</dt>
              <dd>
                {week.week} · {period(week)}
              </dd>
            </div>
            <div>
              <dt>Subject</dt>
              <dd>Groww Weekly Review Pulse | {week.week}</dd>
            </div>
            <div>
              <dt>Recipients ({recipients.length})</dt>
              <dd>{recipients.join(", ")}</dd>
            </div>
            <div>
              <dt>Document target</dt>
              <dd>
                {week.run!.document_url ??
                  "No body-verified weekly Doc available"}
              </dd>
            </div>
          </dl>
          <pre className="report-preview">{week.markdown}</pre>
          <div className="notice">
            <strong>Sending is not available from this workspace.</strong>
            <p>
              This preview lets you check the report and recipients. It does not
              create a draft or send email.
            </p>
          </div>
          <button className="secondary" onClick={() => setReview(false)}>
            Back to settings
          </button>
        </dialog>
      )}
    </div>
  );
}

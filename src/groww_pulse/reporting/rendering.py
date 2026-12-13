"""One canonical report, with escaped HTML derived without another model call."""

import html

from groww_pulse.reporting.contracts import Pulse


def render_text(pulse: Pulse) -> str:
    lines = [
        f"Groww Weekly Review Pulse | {pulse.week_start}–{pulse.week_end}",
        f"Analyzed: {pulse.processed_reviews}/{pulse.eligible_reviews} reviews. "
        + pulse.coverage_note,
    ]
    if pulse.provisional:
        lines.append("Preliminary analysis; quality acceptance remains pending.")
    lines.append(
        "Observed themes (partial)"
        if pulse.processed_reviews < pulse.eligible_reviews
        else "Top themes"
    )
    lines.extend(f"- {t.name}: {t.count} ({t.share:.1%})." for t in pulse.themes)
    if pulse.trend_note:
        lines.extend(["Weekly comparison", pulse.trend_note])
    lines.extend(["What's working well", pulse.working_well, "Review evidence"])
    lines.extend(f"[{i}] “{q.quote}”" for i, q in enumerate(pulse.quotes, 1))
    lines.append("Next actions")
    lines.extend(f"- {a.text}" for a in pulse.actions)
    if pulse.shortages:
        lines.append("Evidence limits: " + "; ".join(pulse.shortages) + ".")
    return "\n".join(lines) + "\n"


def render_html(pulse: Pulse) -> str:
    return (
        '<article><pre style="white-space:pre-wrap">'
        + html.escape(render_text(pulse))
        + "</pre></article>"
    )

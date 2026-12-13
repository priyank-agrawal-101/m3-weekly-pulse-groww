"""Versioned, conservative candidate request/experience groups; no roadmap writes."""

import re

from groww_pulse.analysis.sentiment import (
    Cue,
    Feedback,
    Sentiment,
    matches,
    text_sentiment,
)
from groww_pulse.models import Review

REQUESTS = {
    "sibling-account-relations": (
        "Sibling relationships in family accounts",
        r"\b(?:brother|sister|siblings?)\b",
    ),
    "portfolio-dashboard-fields": (
        "Portfolio fields in one view",
        (
            r"\b(?:share quantity|percentage change|categories holding|"
            r"single window|portfolio categor\w*)\b"
        ),
    ),
    "multi-chart-view": (
        "Multiple chart view",
        r"\b(?:multiple charts?|multi.?charts?)\b",
    ),
    "chart-indicators": (
        "Chart indicators",
        r"\b(?:vwap|indicators?|support resistance|saport resistance)\b",
    ),
    "live-stop-loss-target": (
        "Live stop-loss and target controls",
        r"\b(?:stop.?loss|target move|live screen)\b",
    ),
    "watchlist-capacity": ("Larger watchlist capacity", r"\b(?:watch ?list)\b"),
    "hindi-news-statements": (
        "Hindi language support",
        r"\bhindi\b|हिंदी",
    ),
    "commodity-segment": (
        "Commodity trading availability",
        r"\b(?:commodit\w*|brent crude)\b|कमोडिटी",
    ),
}
EXPERIENCES = {
    "simple-navigation": (
        "Simple navigation and interface",
        (
            r"\b(?:easy (?:to use|to navigate|user interface)|simple (?:ui|"
            r"interface)|clean (?:and easy|interface)|friendly user "
            r"interface)\b|इंटरफेस सरल|उपयोग में आसान"
        ),
    ),
    "quick-transfers": (
        "Quick transfers",
        (
            r"\b(?:instant withdrawals?|quick (?:deposit|transfer)\w*|"
            r"deposits? (?:are |arrive )?(?:quick|instant|fast))\b|ट्रांसफर "
            r"बहुत जल्दी"
        ),
    ),
    "smooth-performance": (
        "Smooth performance",
        (
            r"\b(?:smooth (?:experience|to use|for beginners)|fast and "
            r"smooth|ultimate performance)\b"
        ),
    ),
    "helpful-support": (
        "Helpful support",
        (
            r"\b(?:helpful support|support (?:resolved|helped)|help support|"
            r"good response)\b|अच्छा रिस्पांस"
        ),
    ),
    "easy-onboarding": (
        "Easy account setup",
        (
            r"\b(?:easy (?:account setup|onboarding)|create account .*fast|"
            r"account opening .*quick)\b"
        ),
    ),
}
REQUEST_MARKER = (
    r"\b(?:please (?:add|include|increase|bring)|add|bring back|"
    r"restore|include|increase|removed|missing|not available|no "
    r"longer|need\w* .*update|hope .*added|no (?:commodity|"
    r"commodities))\b|\bmust allow\b|\bcategorize\b|"
    r"\bI want\b|\bcan you add\b|\bnot there anymore\b|"
    r"no कमोडिटी|पुरानी|ऍड करा|\blanguage hindi rahta\b"
)
BUG = (
    r"\b(?:not working|fail\w*|crash\w*|hang\w*|lag\w*|bugs?|"
    r"glitch\w*|never load|keep logout)\b|नहीं खुल|हैंग|மக்கர்"
)
FRICTION = (
    r"\b(?:confus\w*|difficult|hard to|unclear|support|customer "
    r"care|interface|navigation|cannot|can't|unable|deactivate)\b|सुनवाई|कॉस्टमार"
)


def product_labels(
    review: Review, sentiment: Sentiment
) -> tuple[list[Feedback], list[str], list[str], list[Cue]]:
    feedback: list[Feedback] = []
    cues = matches(review, BUG, "feedback:bug")
    _, tone_cues = text_sentiment(review)
    cues = [
        cue
        for cue in cues
        if not any(
            p.kind == "sentiment:positive"
            and p.field == cue.field
            and p.start <= cue.start
            and cue.end <= p.end
            for p in tone_cues
        )
    ]
    if cues:
        feedback.append("bug")
    friction = (
        matches(review, FRICTION, "feedback:usability_issue")
        if sentiment in {"negative", "mixed"}
        else []
    )
    if friction:
        feedback.append("usability_issue")
    cues.extend(friction)
    requested = matches(review, REQUEST_MARKER, "feedback:feature_request")
    rejected = matches(
        review,
        r"\b(?:don't|do not|no need to|never)\s+(?:want to |need to )?"
        r"(?:add|include|increase|restore|bring back)\b|\bno longer need\b",
        "request:negated",
    )
    requested = [
        cue
        for cue in requested
        if not any(
            n.field == cue.field and n.start <= cue.start and cue.end <= n.end
            for n in rejected
        )
    ]
    groups = []
    if requested:
        for key, (_, pattern) in REQUESTS.items():
            evidence = matches(review, pattern, "request:" + key)
            if key == "watchlist-capacity" and not matches(
                review,
                r"\b(?:capacity|size|limit|increase|larger|bigger|600)\b",
                "request:capacity",
            ):
                evidence = []
            # Match a request marker and feature in the same clause, not another ask.
            accepted = []
            for cue in evidence:
                text = getattr(review, cue.field)
                boundaries = list(
                    re.finditer(r"[.!?\n]|\b(?:but|however)\b", text, re.I)
                )
                left = max(
                    [m.end() for m in boundaries if m.end() <= cue.start], default=0
                )
                right = min(
                    [m.start() for m in boundaries if m.start() >= cue.end],
                    default=len(text),
                )
                if any(
                    marker.field == cue.field and left <= marker.start < right
                    for marker in requested
                ):
                    accepted.append(cue)
            evidence = accepted
            if evidence:
                groups.append(key)
                cues.extend(evidence[:2])
        if (
            groups
            or matches(
                review,
                r"\b(?:please add|feature request|I wish|please include|"
                r"must allow|can you add|I want|categorize notifications)\b|ऍड करा",
                "feedback:feature_request",
            )
            or (
                matches(review, r"\bfeature\b", "feedback:feature_request")
                and matches(
                    review, r"\bnot there anymore\b", "feedback:feature_request"
                )
            )
        ):
            feedback.append("feature_request")
            cues.extend(requested[:2])
    experiences = []
    if sentiment in {"positive", "mixed"}:
        feedback.append("praise")
        for key, (_, pattern) in EXPERIENCES.items():
            evidence = matches(review, pattern, "experience:" + key)
            # A positive global label cannot turn a negated feature into praise.
            accepted = []
            for cue in evidence:
                text = getattr(review, cue.field)
                boundaries = list(
                    re.finditer(r"[.!?\n]|\b(?:but|however)\b", text, re.I)
                )
                left = max(
                    [m.end() for m in boundaries if m.end() <= cue.start], default=0
                )
                right = min(
                    [m.start() for m in boundaries if m.start() >= cue.end],
                    default=len(text),
                )
                local, _ = text_sentiment(
                    review.model_copy(update={"title": "", "text": text[left:right]})
                )
                if local == "positive":
                    accepted.append(cue)
            evidence = accepted
            if evidence:
                experiences.append(key)
                cues.extend(evidence[:2])
    return feedback or ["other"], groups, experiences, cues[:48]

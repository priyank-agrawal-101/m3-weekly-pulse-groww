"""Conservative text sentiment with exact cues; ratings are never inputs."""

import re
from typing import Literal

from pydantic import Field, model_validator

from groww_pulse.models import Contract, Review

SECONDARY_VERSION = "secondary-1.2"
SENTIMENTS = ("positive", "neutral", "negative", "mixed", "uncertain")
Sentiment = Literal["positive", "neutral", "negative", "mixed", "uncertain"]
Journey = Literal[
    "signup", "kyc", "funding", "investing", "withdrawals", "cross-journey", "unknown"
]
Feedback = Literal["bug", "usability_issue", "feature_request", "praise", "other"]


class Cue(Contract):
    field: Literal["text", "title"]
    start: int = Field(ge=0)
    end: int = Field(gt=0)
    text: str = Field(min_length=1)
    kind: str = Field(min_length=1, max_length=80)


class SecondaryLabel(Contract):
    store: Literal["google_play", "app_store"]
    review_ref: str = Field(pattern=r"^[0-9a-f]{32}$")
    content_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    policy_version: str = SECONDARY_VERSION
    provenance: Literal["rules", "reviewed"] = "rules"
    sentiment: Sentiment
    journey: Journey
    feedback_types: list[Feedback] = Field(min_length=1, max_length=5)
    request_groups: list[str] = Field(max_length=10)
    positive_experiences: list[str] = Field(max_length=10)
    cues: list[Cue] = Field(max_length=80)

    @model_validator(mode="after")
    def unique_and_consistent(self) -> "SecondaryLabel":
        for values in (
            self.feedback_types,
            self.request_groups,
            self.positive_experiences,
        ):
            if len(values) != len(set(values)):
                raise ValueError("SECONDARY_DUPLICATE_LABEL")
        if self.request_groups and "feature_request" not in self.feedback_types:
            raise ValueError("SECONDARY_REQUEST_TYPE_REQUIRED")
        if self.positive_experiences and self.sentiment not in {"positive", "mixed"}:
            raise ValueError("SECONDARY_POSITIVE_SENTIMENT_REQUIRED")
        return self


def matches(review: Review, pattern: str, kind: str) -> list[Cue]:
    found = []
    for field in ("title", "text"):
        text = getattr(review, field)
        for match in re.finditer(pattern, text, re.I):
            found.append(
                Cue(
                    field=field,
                    start=match.start(),
                    end=match.end(),
                    text=match.group(),
                    kind=kind,
                )
            )
    return found[:8]


POSITIVE = (
    r"\b(?:not bad|no bugs?|no complaints?|no hidden charges|without "
    r"hidden charges|never "
    r"crashes|good|great|excellent|awesome|best|nice|helpful|"
    r"friendly|smooth|doing well|मस्त|நல்லா|"
    r"easy|simple|quick|fast|instant|clean|love|perfect|super|outstanding|amazing)\b"
    r"|अच्छा|अच्छी|बढ़िया|बेहतरीन|शानदार|आसान|तेज|जल्दी"
    r"|\b(?:bahut a[ck]?h[ac]ha|bahut badiya|achha|accha)\b"
)
NEGATIVE = (
    r"\b(?:not (?:good|easy|working|available|correct|there anymore)|"
    r"isn't present|doesn't allow|no (?:support|response)|"
    r"cannot|can't|unable|fail\w*|crash\w*|hang\w*|lag\w*|glitch\w*|bug\w*|"
    r"slow\w*|delay\w*|worst|poor|bad|terrible|difficult|confus\w*|"
    r"disappoint\w*|high(?:er)? (?:charges|fees|brokerage)|hidden charges|"
    r"charges (?:are )?(?:high|higher)|costly|blocked|missing|removed)\b"
    r"|\b(?:very )?high\s+(?:\w+\s+)?(?:brokerage|brokarage|interest|charges)\b"
    r"|மக்கர்"
    r"|नहीं|खराब|परेशानी|दिक्कत|महंगा|\b(?:nahi|bekar|ghatiya)\b"
)


def text_sentiment(review: Review) -> tuple[Sentiment, list[Cue]]:
    positive = matches(review, POSITIVE, "sentiment:positive")
    negative = matches(review, NEGATIVE, "sentiment:negative")
    # A cue inside an explicit negated phrase cannot supply its opposite polarity.
    positive = [
        p
        for p in positive
        if not any(
            n.field == p.field and n.start <= p.start and p.end <= n.end
            for n in negative
        )
    ]
    negative = [
        n
        for n in negative
        if not any(
            p.field == n.field and p.start <= n.start and n.end <= p.end
            for p in positive
        )
    ]
    cues = positive + negative
    if positive and negative:
        return "mixed", cues
    if positive:
        return "positive", cues
    if negative:
        return "negative", cues
    neutral = matches(
        review,
        (
            r"^(?:for trading|investment platform|I use (?:it|this) for "
            r"(?:SIP|investing|trading))\.?$|\bplease (?:add|include)\b|"
            r"\binclude please\b|\bcategorize notifications\b|"
            r"\bcan you add\b|ऍड करा"
        ),
        "sentiment:neutral",
    )
    return ("neutral", neutral) if neutral else ("uncertain", [])

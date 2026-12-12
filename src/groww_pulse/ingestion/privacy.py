"""Conservative pattern checks. Uncertain records retain metadata only."""

import re
from dataclasses import dataclass

POLICY_VERSION = "privacy-2.0"
_PATTERNS = (
    re.compile(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", re.I),
    re.compile(r"(?:https?://|www\.)[^\s<>]+", re.I),
    re.compile(r"(?<!\w)\+?\d[\d ()-]{7,}\d(?!\w)"),
    re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b", re.I),
    re.compile(r"\b[\w.-]+@(?:ok\w+|ybl|ibl|axl|paytm|upi|apl)\b", re.I),
    re.compile(
        r"\b(?:account|customer|client|device|order|ticket|aadhaar|aadhar|pan)"
        r"\s*(?:number|no\.?|id)\s*[:#=-]?\s*[A-Za-z0-9_-]{5,}\b",
        re.I,
    ),
    re.compile(r"\b(?:my name is|this is)\s+[A-Za-z]+(?:\s+[A-Za-z]+){0,2}", re.I),
)
_UNCERTAIN = re.compile(
    r"(?:\b(?:email|phone|mobile|whatsapp|account|customer|client|device|"
    r"aadhaar|aadhar|pan)\s*(?:number|no\.?|id)?\s*[:#=]\s*(?!\[redacted\])\S+)"
    r"|(?:\b(?:my name is|मेरा नाम)\s+(?!\[redacted\])\S+)",
    re.I,
)


@dataclass(frozen=True)
class PrivacyResult:
    text: str
    changed: bool
    uncertain: bool


def sanitize(text: str, author: str = "") -> PrivacyResult:
    original = text
    for pattern in _PATTERNS:
        text = pattern.sub("[redacted]", text)
    if author.strip():
        text = re.sub(
            r"(?<!\w)" + re.escape(author.strip()) + r"(?!\w)",
            "[redacted]",
            text,
            flags=re.I,
        )
    # A second scan catches residual markers after the redaction pass.
    uncertain = bool(_UNCERTAIN.search(text))
    return PrivacyResult(text.strip(), text != original, uncertain)

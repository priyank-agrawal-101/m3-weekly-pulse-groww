"""Journey stages describe evidence, independently of primary topic clusters."""

from groww_pulse.analysis.sentiment import Cue, Journey, matches
from groww_pulse.models import Review

STAGES: dict[Journey, str] = {
    "signup": (
        r"\b(?:sign.?up|register\w*|registration|account opening|create "
        r"(?:an? )?account|onboarding)\b"
    ),
    "kyc": r"\b(?:kyc|re.?kyc|pancard|pan card|identity verification)\b|केवाईसी",
    "funding": (
        r"\b(?:deposit\w*|add(?:ing)? money|fund(?:ing)? (?:my |the "
        r")?account|net banking)\b|जमा"
    ),
    "investing": (
        r"\b(?:invest\w*|trad\w*|stock\w*|shares?|mutual funds?|sip|"
        r"orders?|charts?|f&o|stock options?|call options?|put options?)\b"
        r"|\b(?:buy|sell)\s+(?:some\s+)?options?\b"
        r"|निवेश|ट्रेडिंग"
    ),
    "withdrawals": (
        r"\b(?:withdraw\w*|cash out|withdrawal|swp)\b|निकासी|पैसे (?:नहीं "
        r")?निकल"
    ),
}


def journey(review: Review) -> tuple[Journey, list[Cue]]:
    found = {
        stage: matches(review, pattern, "journey:" + stage)
        for stage, pattern in STAGES.items()
    }
    stages = [stage for stage, cues in found.items() if cues]
    label: Journey = (
        stages[0] if len(stages) == 1 else "cross-journey" if stages else "unknown"
    )
    return label, [cue for cues in found.values() for cue in cues][:16]

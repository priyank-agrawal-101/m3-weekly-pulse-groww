import pytest

from groww_pulse.ingestion.privacy import sanitize


@pytest.mark.parametrize(
    "text",
    [
        "Email alex@example.test please",
        "Call +91 98765 43210",
        "PAN ABCDE1234F",
        "Pay alex@okbank",
        "See https://example.test/private",
        "account id: ABC12345",
    ],
)
def test_redaction(text):
    result = sanitize(text)
    assert result.changed
    assert "[redacted]" in result.text
    assert not result.uncertain


def test_uncertain_and_language():
    assert sanitize("account id: ab").uncertain
    assert sanitize("मेरा नाम राहुल है").uncertain
    assert sanitize("निकासी में परेशानी है").text == "निकासी में परेशानी है"
    assert sanitize("Best").text == "Best"
    assert sanitize("account opening is slow").text == "account opening is slow"

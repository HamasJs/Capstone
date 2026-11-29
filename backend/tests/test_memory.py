from app.memory.service import extract_explicit_preference


def test_extracts_explicit_remember_request() -> None:
    assert (
        extract_explicit_preference("Remember that reports should be concise")
        == "reports should be concise"
    )


def test_extracts_operational_preference_with_original_case() -> None:
    preference = "When preparing reminders, sign them as Finance Team"
    assert extract_explicit_preference(preference) == preference


def test_does_not_memorize_ordinary_question() -> None:
    assert extract_explicit_preference("What is the refund policy?") is None

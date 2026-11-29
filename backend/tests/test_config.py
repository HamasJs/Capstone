from app.core.config import Settings


def test_cors_origins_accept_compose_comma_separated_value(monkeypatch) -> None:
    monkeypatch.setenv(
        "BACKEND_CORS_ORIGINS",
        "http://localhost:3000,https://operations.example.com",
    )

    settings = Settings(_env_file=None)

    assert settings.backend_cors_origins == [
        "http://localhost:3000",
        "https://operations.example.com",
    ]


def test_settings_accept_explicit_env_file(tmp_path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("GEMINI_API_KEY=test-key\n", encoding="utf-8")

    settings = Settings(_env_file=env_file)

    assert settings.gemini_api_key == "test-key"

"""Tests for strict email OTP verification and Google ID token verification."""

from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient

import database
import main


def _setup_temp_db(tmp_path, monkeypatch):
    db_file = str(tmp_path / "test_auth.db")
    monkeypatch.setattr(database, "DB_FILE", db_file)
    database.init_db()
    return TestClient(main.app)


def test_register_requires_smtp_and_never_auto_logs_in(tmp_path, monkeypatch):
    client = _setup_temp_db(tmp_path, monkeypatch)
    monkeypatch.delenv("SMTP_USER", raising=False)
    monkeypatch.delenv("SMTP_PASSWORD", raising=False)

    res = client.post(
        "/api/auth/register",
        json={"name": "Test User", "email": "test@example.com", "password": "password123"}
    )
    assert res.status_code == 503
    assert "token" not in res.json()


def test_register_otp_verification_and_login_flow(tmp_path, monkeypatch):
    client = _setup_temp_db(tmp_path, monkeypatch)
    sent_codes = []

    def fake_send(to_email, name, code):
        sent_codes.append((to_email, code))

    monkeypatch.setattr(main, "send_verification_email", fake_send)

    # 1. Register -> no token returned yet
    reg = client.post(
        "/api/auth/register",
        json={"name": "Piyush", "email": "piyush@example.com", "password": "password123"}
    )
    assert reg.status_code == 200
    reg_data = reg.json()
    assert reg_data["requires_verification"] is True
    assert "token" not in reg_data
    assert len(sent_codes) == 1
    otp = sent_codes[0][1]

    # 2. Login before verification -> blocked with 403
    login_unverified = client.post(
        "/api/auth/login",
        json={"email": "piyush@example.com", "password": "password123"}
    )
    assert login_unverified.status_code == 403

    # 3. Wrong OTP -> 400
    bad_verify = client.post(
        "/api/auth/verify-email",
        json={"email": "piyush@example.com", "code": "000000" if otp != "000000" else "999999"}
    )
    assert bad_verify.status_code == 400

    # 4. Correct OTP -> 200 with token
    good_verify = client.post(
        "/api/auth/verify-email",
        json={"email": "piyush@example.com", "code": otp}
    )
    assert good_verify.status_code == 200
    assert good_verify.json()["token"]
    assert good_verify.json()["user"]["email"] == "piyush@example.com"

    # 5. Login after verification -> 200
    login_ok = client.post(
        "/api/auth/login",
        json={"email": "piyush@example.com", "password": "password123"}
    )
    assert login_ok.status_code == 200
    assert login_ok.json()["token"]


def test_google_auth_rejects_unconfigured_and_invalid_tokens(tmp_path, monkeypatch):
    client = _setup_temp_db(tmp_path, monkeypatch)

    # Missing GOOGLE_CLIENT_ID -> 503
    monkeypatch.delenv("GOOGLE_CLIENT_ID", raising=False)
    res_unconf = client.post("/api/auth/google", json={"credential": "fake.jwt.token"})
    assert res_unconf.status_code == 503

    # Configured GOOGLE_CLIENT_ID but invalid token -> 401
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "test-client-id.apps.googleusercontent.com")
    res_bad = client.post("/api/auth/google", json={"credential": "not-a-jwt"})
    assert res_bad.status_code == 401

    # Valid verified Google token -> 200
    with patch.object(
        main,
        "verify_google_id_token",
        new=AsyncMock(return_value={"email": "verified@gmail.com", "name": "Verified User", "picture": None})
    ):
        res_ok = client.post("/api/auth/google", json={"credential": "header.payload.sig"})
        assert res_ok.status_code == 200
        assert res_ok.json()["user"]["email"] == "verified@gmail.com"
        assert res_ok.json()["user"]["auth_provider"] == "google"


def test_catalog_import_requires_auth(tmp_path, monkeypatch):
    client = _setup_temp_db(tmp_path, monkeypatch)
    res = client.post("/api/catalog/import?exchange=NSE", files={"file": ("test.csv", b"SYMBOL,NAME\n", "text/csv")})
    assert res.status_code == 401

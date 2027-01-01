from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from civiccourt.main import app, _dispose_workpaper_repository
from civiccourt.persistence import CourtWorkpaperRepository


client = TestClient(app)


def _auth_headers(token: str = "reader-token") -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _staff_headers() -> dict[str, str]:
    return {"X-CivicCourt-Staff-Key": "staff-token", "X-CivicCourt-Role": "staff"}


def test_repository_persists_form_and_hearing_prep(tmp_path: Path) -> None:
    db_path = tmp_path / "civiccourt.db"
    db_url = f"sqlite+pysqlite:///{db_path.as_posix()}"

    repository = CourtWorkpaperRepository(db_url=db_url)
    form = repository.create_form(case_id="MC-100", form_type="summons", fields=["name"])
    prep = repository.create_hearing_prep(case_id="MC-100", docket_items=["Confirm interpreter"])
    repository.engine.dispose()

    reloaded = CourtWorkpaperRepository(db_url=db_url)
    stored_form = reloaded.get_form(form.form_id)
    stored_prep = reloaded.get_hearing_prep(prep.prep_id)
    reloaded.engine.dispose()

    assert stored_form is not None
    assert stored_form.case_id == "MC-100"
    assert stored_form.not_filed is True
    assert stored_prep is not None
    assert stored_prep.not_scheduling is True
    assert stored_prep.checklist == ("Confirm interpreter",)
    db_path.unlink()


def test_workpaper_persistence_api_round_trip(monkeypatch, tmp_path: Path) -> None:
    db_path = tmp_path / "civiccourt-api.db"
    monkeypatch.setenv("CIVICCOURT_WORKPAPER_DB_URL", f"sqlite+pysqlite:///{db_path.as_posix()}")
    monkeypatch.setenv(
        "CIVICCOURT_AUTH_TOKEN_ROLES",
        '{"reader-token": ["workpaper_reader"], "admin-token": ["court_clerk_admin"]}',
    )
    monkeypatch.setenv("CIVICCOURT_STAFF_API_KEY", "staff-token")
    _dispose_workpaper_repository()

    created_form = client.post(
        "/api/v1/civiccourt/form-draft",
        headers=_staff_headers(),
        json={"case_id": "MC-100", "form_type": "summons", "fields": ["name"]},
    )
    form_id = created_form.json()["form_id"]
    fetched_form = client.get(f"/api/v1/civiccourt/form-draft/{form_id}", headers=_auth_headers())
    created_prep = client.post(
        "/api/v1/civiccourt/hearing-prep",
        headers=_staff_headers(),
        json={"case_id": "MC-100", "docket_items": ["Confirm interpreter"]},
    )
    prep_id = created_prep.json()["prep_id"]
    fetched_prep = client.get(
        f"/api/v1/civiccourt/hearing-prep/{prep_id}",
        headers=_auth_headers("admin-token"),
    )

    _dispose_workpaper_repository()
    monkeypatch.delenv("CIVICCOURT_WORKPAPER_DB_URL")
    monkeypatch.delenv("CIVICCOURT_AUTH_TOKEN_ROLES")
    monkeypatch.delenv("CIVICCOURT_STAFF_API_KEY")

    assert created_form.status_code == 200
    assert form_id
    assert fetched_form.status_code == 200
    assert fetched_form.json()["not_filed"] is True
    assert created_prep.status_code == 200
    assert prep_id
    assert fetched_prep.status_code == 200
    assert fetched_prep.json()["not_scheduling"] is True
    db_path.unlink()


def test_get_form_without_auth_config_returns_actionable_503(monkeypatch) -> None:
    monkeypatch.delenv("CIVICCOURT_WORKPAPER_DB_URL", raising=False)
    monkeypatch.delenv("CIVICCOURT_AUTH_TOKEN_ROLES", raising=False)
    _dispose_workpaper_repository()

    response = client.get("/api/v1/civiccourt/form-draft/example")

    assert response.status_code == 503
    detail = response.json()["detail"]
    assert detail["message"] == "Townlight Courts persisted workpaper retrieval auth is not configured."
    assert "Set CIVICCOURT_AUTH_TOKEN_ROLES" in detail["fix"]


def test_get_form_requires_bearer_token(monkeypatch, tmp_path: Path) -> None:
    db_path = tmp_path / "civiccourt-auth.db"
    monkeypatch.setenv("CIVICCOURT_WORKPAPER_DB_URL", f"sqlite+pysqlite:///{db_path.as_posix()}")
    monkeypatch.setenv("CIVICCOURT_AUTH_TOKEN_ROLES", '{"reader-token": ["workpaper_reader"]}')
    monkeypatch.setenv("CIVICCOURT_STAFF_API_KEY", "staff-token")
    _dispose_workpaper_repository()

    created_form = client.post(
        "/api/v1/civiccourt/form-draft",
        headers=_staff_headers(),
        json={"case_id": "MC-100", "form_type": "summons", "fields": ["name"]},
    )
    form_id = created_form.json()["form_id"]
    response = client.get(f"/api/v1/civiccourt/form-draft/{form_id}")

    _dispose_workpaper_repository()
    monkeypatch.delenv("CIVICCOURT_WORKPAPER_DB_URL")
    monkeypatch.delenv("CIVICCOURT_AUTH_TOKEN_ROLES")
    monkeypatch.delenv("CIVICCOURT_STAFF_API_KEY")

    assert response.status_code == 401
    detail = response.json()["detail"]
    assert detail["message"] == "Bearer token required."
    assert "Authorization header" in detail["fix"]
    db_path.unlink()


def test_get_hearing_prep_missing_id_returns_actionable_404(monkeypatch, tmp_path: Path) -> None:
    db_path = tmp_path / "civiccourt-missing.db"
    monkeypatch.setenv("CIVICCOURT_WORKPAPER_DB_URL", f"sqlite+pysqlite:///{db_path.as_posix()}")
    monkeypatch.setenv("CIVICCOURT_AUTH_TOKEN_ROLES", '{"reader-token": ["workpaper_reader"]}')
    _dispose_workpaper_repository()

    response = client.get("/api/v1/civiccourt/hearing-prep/missing", headers=_auth_headers())

    _dispose_workpaper_repository()
    monkeypatch.delenv("CIVICCOURT_WORKPAPER_DB_URL")
    monkeypatch.delenv("CIVICCOURT_AUTH_TOKEN_ROLES")

    assert response.status_code == 404
    detail = response.json()["detail"]
    assert detail["message"] == "Hearing prep record not found."
    assert "POST /api/v1/civiccourt/hearing-prep" in detail["fix"]
    db_path.unlink()


def test_get_hearing_prep_requires_bearer_token_and_allowed_role(monkeypatch, tmp_path: Path) -> None:
    db_path = tmp_path / "civiccourt-hearing-auth.db"
    monkeypatch.setenv("CIVICCOURT_WORKPAPER_DB_URL", f"sqlite+pysqlite:///{db_path.as_posix()}")
    monkeypatch.setenv(
        "CIVICCOURT_AUTH_TOKEN_ROLES",
        '{"reader-token": ["workpaper_reader"], "viewer-token": ["viewer"]}',
    )
    monkeypatch.setenv("CIVICCOURT_STAFF_API_KEY", "staff-token")
    _dispose_workpaper_repository()

    created_prep = client.post(
        "/api/v1/civiccourt/hearing-prep",
        headers=_staff_headers(),
        json={"case_id": "MC-100", "docket_items": ["Confirm interpreter"]},
    )
    prep_id = created_prep.json()["prep_id"]
    missing = client.get(f"/api/v1/civiccourt/hearing-prep/{prep_id}")
    wrong_role = client.get(
        f"/api/v1/civiccourt/hearing-prep/{prep_id}",
        headers=_auth_headers("viewer-token"),
    )

    _dispose_workpaper_repository()
    monkeypatch.delenv("CIVICCOURT_WORKPAPER_DB_URL")
    monkeypatch.delenv("CIVICCOURT_AUTH_TOKEN_ROLES")
    monkeypatch.delenv("CIVICCOURT_STAFF_API_KEY")

    assert missing.status_code == 401
    assert missing.json()["detail"]["message"] == "Bearer token required."
    assert wrong_role.status_code == 403
    assert wrong_role.json()["detail"]["message"] == "Bearer token lacks an allowed role."
    db_path.unlink()


def test_get_form_requires_allowed_role(monkeypatch, tmp_path: Path) -> None:
    db_path = tmp_path / "civiccourt-form-auth.db"
    monkeypatch.setenv("CIVICCOURT_WORKPAPER_DB_URL", f"sqlite+pysqlite:///{db_path.as_posix()}")
    monkeypatch.setenv(
        "CIVICCOURT_AUTH_TOKEN_ROLES",
        '{"reader-token": ["workpaper_reader"], "viewer-token": ["viewer"]}',
    )
    monkeypatch.setenv("CIVICCOURT_STAFF_API_KEY", "staff-token")
    _dispose_workpaper_repository()

    created_form = client.post(
        "/api/v1/civiccourt/form-draft",
        headers=_staff_headers(),
        json={"case_id": "MC-100", "form_type": "summons", "fields": ["name"]},
    )
    form_id = created_form.json()["form_id"]
    wrong_role = client.get(
        f"/api/v1/civiccourt/form-draft/{form_id}",
        headers=_auth_headers("viewer-token"),
    )

    _dispose_workpaper_repository()
    monkeypatch.delenv("CIVICCOURT_WORKPAPER_DB_URL")
    monkeypatch.delenv("CIVICCOURT_AUTH_TOKEN_ROLES")
    monkeypatch.delenv("CIVICCOURT_STAFF_API_KEY")

    assert wrong_role.status_code == 403
    assert wrong_role.json()["detail"]["message"] == "Bearer token lacks an allowed role."
    db_path.unlink()


def test_empty_workpaper_db_url_is_treated_as_unset(monkeypatch) -> None:
    monkeypatch.setenv("CIVICCOURT_WORKPAPER_DB_URL", "")
    monkeypatch.setenv("CIVICCOURT_STAFF_API_KEY", "staff-token")
    monkeypatch.setenv("CIVICCOURT_AUTH_TOKEN_ROLES", '{"reader-token": ["workpaper_reader"]}')
    _dispose_workpaper_repository()

    stateless = client.post(
        "/api/v1/civiccourt/form-draft",
        json={"case_id": "MC-100", "form_type": "summons", "fields": ["name"]},
    )
    form_get = client.get("/api/v1/civiccourt/form-draft/example", headers=_auth_headers())
    prep_get = client.get("/api/v1/civiccourt/hearing-prep/example", headers=_auth_headers())

    _dispose_workpaper_repository()
    monkeypatch.delenv("CIVICCOURT_WORKPAPER_DB_URL")
    monkeypatch.delenv("CIVICCOURT_AUTH_TOKEN_ROLES")
    monkeypatch.delenv("CIVICCOURT_STAFF_API_KEY")

    assert stateless.status_code == 200
    assert stateless.json()["form_id"] is None
    for response in (form_get, prep_get):
        assert response.status_code == 503
        detail = response.json()["detail"]
        assert detail["message"] == "Townlight Courts workpaper persistence is not configured."
        assert "Set CIVICCOURT_WORKPAPER_DB_URL" in detail["fix"]


def test_bad_workpaper_db_url_returns_actionable_503(monkeypatch) -> None:
    monkeypatch.setenv("CIVICCOURT_WORKPAPER_DB_URL", "not-a-valid-database-url")
    monkeypatch.setenv("CIVICCOURT_STAFF_API_KEY", "staff-token")
    monkeypatch.setenv("CIVICCOURT_AUTH_TOKEN_ROLES", '{"reader-token": ["workpaper_reader"]}')
    _dispose_workpaper_repository()

    try:
        post_response = client.post(
            "/api/v1/civiccourt/form-draft",
            headers=_staff_headers(),
            json={"case_id": "MC-100", "form_type": "summons", "fields": ["name"]},
        )
        get_response = client.get(
            "/api/v1/civiccourt/hearing-prep/example",
            headers=_auth_headers(),
        )
    finally:
        _dispose_workpaper_repository()
        monkeypatch.delenv("CIVICCOURT_WORKPAPER_DB_URL")
        monkeypatch.delenv("CIVICCOURT_AUTH_TOKEN_ROLES")
        monkeypatch.delenv("CIVICCOURT_STAFF_API_KEY")

    for response in (post_response, get_response):
        assert response.status_code == 503
        detail = response.json()["detail"]
        assert detail["message"] == "Townlight Courts workpaper persistence is unavailable."
        assert "CIVICCOURT_WORKPAPER_DB_URL" in detail["fix"]

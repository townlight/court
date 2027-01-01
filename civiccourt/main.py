"""FastAPI runtime foundation for Townlight Courts."""

import math
import os
from typing import Annotated, Any
from uuid import UUID

from townlight_core import __version__ as CIVICCORE_VERSION
from townlight_core.auth import AuthenticatedPrincipal, authorize_bearer_roles, staff_key_gate
from sqlalchemy.exc import SQLAlchemyError
from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import AfterValidator, BaseModel, Field

from civiccourt import __version__
from civiccourt.agent_ready import mount_court_agent_ready
from civiccourt.case_search import CourtRecord, search_court_records
from civiccourt.forms import draft_court_form
from civiccourt.hearings import build_hearing_prep_checklist
from civiccourt.persistence import CourtWorkpaperRepository, StoredCourtForm, StoredHearingPrep
from civiccourt.procedure import CourtProcedureSource, answer_procedure_question
from civiccourt.public_ui import render_public_lookup_page

app = FastAPI(
    title='Townlight Courts',
    version=__version__,
    description='Municipal court clerk document and procedure support foundation for Townlight.',
)

_workpaper_repository: CourtWorkpaperRepository | None = None
_workpaper_db_url: str | None = None
_workpaper_bearer = HTTPBearer(auto_error=False)
_require_staff_key = staff_key_gate("CIVICCOURT_STAFF_API_KEY", "X-CivicCourt-Staff-Key")


def _require_workpaper_staff(
    role: str | None = Header(default=None, alias="X-CivicCourt-Role"),
    staff_key: str | None = Header(default=None, alias="X-CivicCourt-Staff-Key"),
) -> AuthenticatedPrincipal | None:
    if _workpaper_database_url() is None:
        return None
    return _require_staff_key(role=role, staff_key=staff_key)


@app.get("/favicon.ico", include_in_schema=False)
def favicon() -> Response:
    """Return an empty favicon response so browser QA has a clean console."""

    return Response(status_code=204)

PROCEDURE_SOURCES = [
    CourtProcedureSource(
        "c1",
        "Municipal court local rules",
        "Court clerk procedure, forms, hearings, and docket preparation rules",
        "Municipal Court Local Rule 1",
    )
]

SAMPLE_RECORDS = [
    CourtRecord("MC-100", "Public parking citation", "Citation hearing continued.", "Docket 100"),
    CourtRecord("MC-SEALED", "Sealed juvenile matter", "Restricted.", "Docket sealed", sealed=True),
]


def _sanitize_for_json(value: Any) -> Any:
    if isinstance(value, str):
        return value.encode("utf-8", errors="replace").decode("utf-8")
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    if isinstance(value, float) and not math.isfinite(value):
        return str(value)
    if isinstance(value, list):
        return [_sanitize_for_json(item) for item in value]
    if isinstance(value, dict):
        return {
            _sanitize_for_json(key) if isinstance(key, (str, bytes)) else key: _sanitize_for_json(item)
            for key, item in value.items()
        }
    return value


@app.exception_handler(RequestValidationError)
async def _validation_error_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    errors = exc.errors()
    try:
        detail = _sanitize_for_json(
            jsonable_encoder(errors, custom_encoder={bytes: lambda b: b.decode("utf-8", "replace")})
        )
    except RecursionError:
        trimmed = [
            {key: value for key, value in error.items() if key != "input"}
            for error in errors
        ]
        detail = _sanitize_for_json(
            jsonable_encoder(trimmed, custom_encoder={bytes: lambda b: b.decode("utf-8", "replace")})
        )
    return JSONResponse(status_code=422, content={"detail": detail})


def _require_utf8(value: str) -> str:
    if "\x00" in value:
        raise ValueError("Text must not contain NUL characters.")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError as exc:
        raise ValueError("Text must be valid UTF-8.") from exc
    return value


Utf8Text = Annotated[str, AfterValidator(_require_utf8)]
CaseIdText = Annotated[str, Field(max_length=160), AfterValidator(_require_utf8)]
FormTypeText = Annotated[str, Field(max_length=255), AfterValidator(_require_utf8)]


class ProcedureQuestionRequest(BaseModel):
    question: Utf8Text


class FormDraftRequest(BaseModel):
    case_id: CaseIdText
    form_type: FormTypeText
    fields: list[Utf8Text]


class CourtSearchRequest(BaseModel):
    query: Utf8Text


class HearingPrepRequest(BaseModel):
    case_id: CaseIdText
    docket_items: list[Utf8Text]


@app.get("/")
def root() -> dict[str, str]:
    return {
        "name": "CivicCourt",
        "version": __version__,
        "status": "court clerk support foundation plus workpaper persistence",
        "message": (
            "Townlight Courts procedure Q&A, form drafts, restricted-record-aware search, hearing "
            "prep checklists, optional database-backed form and hearing-prep workpapers, and public UI "
            "foundation are online; court case management, e-filing, warrant issuance, judicial decisions, "
            "legal advice, live LLM calls, and court CMS connectors are not implemented yet."
        ),
        "next_step": (
            "Post-v0.1.2 roadmap: isolated deployment profile, SSO-aligned clerk access, "
            "and read-only court CMS adapters"
        ),
    }


@app.get("/health")
def health() -> dict[str, str]:
    return {
        "status": "ok",
        "service": "civiccourt",
        "version": __version__,
        "civiccore_version": CIVICCORE_VERSION,
    }


@app.get("/civiccourt", response_class=HTMLResponse)
def public_page() -> str:
    return render_public_lookup_page()


@app.post("/api/v1/civiccourt/procedure-answer")
def procedure_answer(request: ProcedureQuestionRequest) -> dict[str, object]:
    return answer_procedure_question(request.question, PROCEDURE_SOURCES).__dict__


@app.post("/api/v1/civiccourt/form-draft")
def form_draft(
    request: FormDraftRequest,
    _staff: AuthenticatedPrincipal | None = Depends(_require_workpaper_staff),
) -> dict[str, object]:
    if _workpaper_database_url() is not None:
        try:
            stored = _get_workpaper_repository().create_form(
                case_id=request.case_id,
                form_type=request.form_type,
                fields=request.fields,
            )
        except (SQLAlchemyError, OSError) as exc:
            raise _workpaper_unavailable_503() from exc
        return _stored_form_response(stored)

    draft = draft_court_form(request.case_id, request.form_type, request.fields)
    payload = draft.__dict__
    payload["form_id"] = None
    return payload


def _require_workpaper_reader(
    credentials: HTTPAuthorizationCredentials | None = Depends(_workpaper_bearer),
) -> AuthenticatedPrincipal:
    return authorize_bearer_roles(
        credentials,
        service_name='Townlight Courts',
        feature_name="persisted workpaper retrieval",
        token_roles_env_var="CIVICCOURT_AUTH_TOKEN_ROLES",
        allowed_roles={"workpaper_reader", "court_clerk_admin"},
    )


@app.get("/api/v1/civiccourt/form-draft/{form_id}")
def get_form_draft(
    form_id: str,
    _principal: AuthenticatedPrincipal = Depends(_require_workpaper_reader),
) -> dict[str, object]:
    if _workpaper_database_url() is None:
        raise HTTPException(
            status_code=503,
            detail={
                "message": "Townlight Courts workpaper persistence is not configured.",
                "fix": "Set CIVICCOURT_WORKPAPER_DB_URL to retrieve persisted court form draft records.",
            },
        )
    if not _is_valid_workpaper_id(form_id):
        raise HTTPException(
            status_code=404,
            detail={
                "message": "Court form draft record not found.",
                "fix": "Use a form_id returned by POST /api/v1/civiccourt/form-draft.",
            },
        )
    try:
        stored = _get_workpaper_repository().get_form(form_id)
    except (SQLAlchemyError, OSError) as exc:
        raise _workpaper_unavailable_503() from exc
    if stored is None:
        raise HTTPException(
            status_code=404,
            detail={
                "message": "Court form draft record not found.",
                "fix": "Use a form_id returned by POST /api/v1/civiccourt/form-draft.",
            },
        )
    return _stored_form_response(stored)


@app.post("/api/v1/civiccourt/search")
def record_search(request: CourtSearchRequest) -> dict[str, object]:
    return search_court_records(request.query, SAMPLE_RECORDS).__dict__


@app.post("/api/v1/civiccourt/hearing-prep")
def hearing_prep(
    request: HearingPrepRequest,
    _staff: AuthenticatedPrincipal | None = Depends(_require_workpaper_staff),
) -> dict[str, object]:
    if _workpaper_database_url() is not None:
        try:
            stored = _get_workpaper_repository().create_hearing_prep(
                case_id=request.case_id,
                docket_items=request.docket_items,
            )
        except (SQLAlchemyError, OSError) as exc:
            raise _workpaper_unavailable_503() from exc
        return _stored_hearing_prep_response(stored)

    prep = build_hearing_prep_checklist(request.case_id, request.docket_items)
    payload = prep.__dict__
    payload["prep_id"] = None
    return payload


@app.get("/api/v1/civiccourt/hearing-prep/{prep_id}")
def get_hearing_prep(
    prep_id: str,
    _principal: AuthenticatedPrincipal = Depends(_require_workpaper_reader),
) -> dict[str, object]:
    if _workpaper_database_url() is None:
        raise HTTPException(
            status_code=503,
            detail={
                "message": "Townlight Courts workpaper persistence is not configured.",
                "fix": "Set CIVICCOURT_WORKPAPER_DB_URL to retrieve persisted hearing prep records.",
            },
        )
    if not _is_valid_workpaper_id(prep_id):
        raise HTTPException(
            status_code=404,
            detail={
                "message": "Hearing prep record not found.",
                "fix": "Use a prep_id returned by POST /api/v1/civiccourt/hearing-prep.",
            },
        )
    try:
        stored = _get_workpaper_repository().get_hearing_prep(prep_id)
    except (SQLAlchemyError, OSError) as exc:
        raise _workpaper_unavailable_503() from exc
    if stored is None:
        raise HTTPException(
            status_code=404,
            detail={
                "message": "Hearing prep record not found.",
                "fix": "Use a prep_id returned by POST /api/v1/civiccourt/hearing-prep.",
            },
        )
    return _stored_hearing_prep_response(stored)


def _workpaper_database_url() -> str | None:
    return os.environ.get("CIVICCOURT_WORKPAPER_DB_URL", "").strip() or None


def _is_valid_workpaper_id(value: str) -> bool:
    try:
        UUID(value)
    except (AttributeError, TypeError, ValueError):
        return False
    return True


def _workpaper_unavailable_503() -> HTTPException:
    return HTTPException(
        status_code=503,
        detail={
            "message": "Townlight Courts workpaper persistence is unavailable.",
            "fix": "Check CIVICCOURT_WORKPAPER_DB_URL and database connectivity, then retry.",
        },
    )


def _get_workpaper_repository() -> CourtWorkpaperRepository:
    global _workpaper_db_url, _workpaper_repository
    db_url = _workpaper_database_url()
    if db_url is None:
        raise RuntimeError("CIVICCOURT_WORKPAPER_DB_URL is not configured.")
    if _workpaper_repository is None or db_url != _workpaper_db_url:
        _dispose_workpaper_repository()
        try:
            repository = CourtWorkpaperRepository(db_url=db_url)
        except (SQLAlchemyError, ImportError, ValueError, OSError) as exc:
            raise _workpaper_unavailable_503() from exc
        _workpaper_repository = repository
        _workpaper_db_url = db_url
    return _workpaper_repository


def _dispose_workpaper_repository() -> None:
    global _workpaper_repository
    if _workpaper_repository is not None:
        _workpaper_repository.engine.dispose()
        _workpaper_repository = None


def _stored_form_response(stored: StoredCourtForm) -> dict[str, object]:
    return {
        "form_id": stored.form_id,
        "case_id": stored.case_id,
        "form_type": stored.form_type,
        "fields": list(stored.fields),
        "clerk_review_required": stored.clerk_review_required,
        "not_filed": stored.not_filed,
        "boundary": stored.boundary,
        "created_at": stored.created_at.isoformat(),
    }


def _stored_hearing_prep_response(stored: StoredHearingPrep) -> dict[str, object]:
    return {
        "prep_id": stored.prep_id,
        "case_id": stored.case_id,
        "checklist": list(stored.checklist),
        "clerk_review_required": stored.clerk_review_required,
        "not_scheduling": stored.not_scheduling,
        "created_at": stored.created_at.isoformat(),
    }


mount_court_agent_ready(app)

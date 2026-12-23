"""인증 라우터(TRD 14.1). OIDC(``/auth/login``·``/auth/callback``)는 같은 세션 계층 위에 붙는다."""

from __future__ import annotations

import hmac
import logging
from datetime import timedelta

from fastapi import APIRouter, Request, Response
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field

from ontobot.api.deps import Db, SettingsDep, User
from ontobot.api.errors import ProblemError
from ontobot.config import Settings
from ontobot.db.models.security import AppUser
from ontobot.security import admin, audit, oidc
from ontobot.security.auth import (
    IssuedSession,
    authenticate_local,
    create_session,
    login_throttle,
    revoke_session,
)
from ontobot.security.rbac import role_names

router = APIRouter(prefix="/auth", tags=["auth"])
log = logging.getLogger(__name__)


class LocalLogin(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)


class Providers(BaseModel):
    local: bool
    oidc: bool


class Me(BaseModel):
    id: int
    display_name: str
    roles: list[str]
    # 로컬 계정이고 로컬 로그인이 켜져 있을 때만 — 화면이 비밀번호 변경 메뉴를 그릴지 정한다.
    can_change_password: bool


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=256)
    new_password: str = Field(min_length=1, max_length=256)


def _login_locked() -> ProblemError:
    return ProblemError(
        429,
        "로그인 실패가 이어져 잠시 막았습니다. 5분 뒤 다시 시도하세요",
        code="login_locked",
    )


def set_session_cookie(response: Response, settings: Settings, issued: IssuedSession) -> None:
    response.set_cookie(
        settings.session_cookie_name,
        issued.token,
        expires=issued.expires_at,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        path="/",
    )


@router.post("/local/login", response_model=Me)
async def local_login(
    body: LocalLogin, request: Request, response: Response, db: Db, settings: SettingsDep
) -> Me:
    if not settings.local_auth_enabled:
        raise ProblemError(404, "로컬 로그인이 꺼져 있습니다", code="local_auth_disabled")
    client = request.client.host if request.client else "?"
    if login_throttle.locked(body.username, client):
        # 막힌 동안은 비밀번호를 확인하지 않는다 — 맞는 비밀번호여도 잠금이 풀릴 때까지 기다린다.
        audit.record(
            db,
            audit.LOGIN_FAILED,
            actor_id=None,
            payload={"username": body.username, "reason": "locked"},
        )
        await db.commit()
        raise _login_locked()
    user = await authenticate_local(db, body.username, body.password)
    if user is None:
        login_throttle.failed(body.username, client)
        audit.record(db, audit.LOGIN_FAILED, actor_id=None, payload={"username": body.username})
        await db.commit()  # 실패 기록은 응답 오류와 무관하게 남긴다
        # 계정이 없는지·비밀번호가 틀렸는지·정지됐는지 가르지 않는다.
        raise ProblemError(
            401, "아이디 또는 비밀번호가 올바르지 않습니다", code="invalid_credentials"
        )
    login_throttle.succeeded(body.username, client)
    issued = await create_session(
        db, user, method="local", ttl=timedelta(hours=settings.session_ttl_hours)
    )
    audit.record(db, audit.LOGIN, actor_id=user.id, payload={"method": "local"})
    set_session_cookie(response, settings, issued)
    return Me(
        id=user.id,
        display_name=user.display_name,
        roles=sorted(await role_names(db, user.id)),
        can_change_password=True,
    )


@router.post("/logout", status_code=204)
async def logout(request: Request, response: Response, db: Db, settings: SettingsDep) -> None:
    token = request.cookies.get(settings.session_cookie_name)
    if token:
        user_id = await revoke_session(db, token)
        if user_id is not None:
            audit.record(db, audit.LOGOUT, actor_id=user_id)
    response.delete_cookie(settings.session_cookie_name, path="/")


@router.get("/me", response_model=Me)
async def me(user: User, db: Db, settings: SettingsDep) -> Me:
    account = await db.get_one(AppUser, user.id)
    return Me(
        id=user.id,
        display_name=user.display_name,
        roles=sorted(user.roles),
        can_change_password=settings.local_auth_enabled and admin.is_local(account),
    )


@router.put("/password", status_code=204)
async def change_password(
    body: PasswordChange, request: Request, user: User, db: Db, settings: SettingsDep
) -> None:
    """본인 비밀번호 변경. 지금 세션만 남기고 다른 기기의 세션은 끊는다."""
    if not settings.local_auth_enabled:
        raise ProblemError(404, "로컬 로그인이 꺼져 있습니다", code="local_auth_disabled")
    username = (await db.get_one(AppUser, user.id)).username or ""
    client = request.client.host if request.client else "?"
    # 열린 세션으로 비밀번호를 맞혀 보지 못하게 로그인과 같은 셈을 쓴다.
    if login_throttle.locked(username, client):
        raise _login_locked()
    try:
        await admin.change_own_password(
            db,
            user_id=user.id,
            current=body.current_password,
            new=body.new_password,
            keep_token=request.cookies.get(settings.session_cookie_name),
        )
    except admin.AdminError as e:
        if e.code == "wrong_password":
            login_throttle.failed(username, client)
            audit.record(
                db,
                audit.LOGIN_FAILED,
                actor_id=user.id,
                payload={"username": username, "reason": "password_change"},
            )
            await db.commit()  # 실패 기록은 응답 오류와 무관하게 남긴다
        raise ProblemError(e.status, str(e), code=e.code) from e
    login_throttle.clear(username)


@router.get("/providers", response_model=Providers)
async def providers(settings: SettingsDep) -> Providers:
    """로그인 화면이 어떤 버튼을 그릴지 정한다(로컬 계정은 운영에서 끌 수 있다)."""
    return Providers(local=settings.local_auth_enabled, oidc=settings.oidc_enabled)


def _front(settings: Settings, path: str) -> str:
    return f"{settings.frontend_base_url.rstrip('/')}{path}"


# 로그인을 시작한 브라우저 표시 — 콜백의 state 가 이 쿠키 값과 같아야 한다(로그인 CSRF 방지).
OIDC_STATE_COOKIE = "ontobot_oidc_state"


@router.get("/login", response_class=RedirectResponse, status_code=302)
async def oidc_login(
    db: Db, settings: SettingsDep, return_to: str | None = None
) -> RedirectResponse:
    if not settings.oidc_enabled:
        raise ProblemError(404, "SSO 로그인이 설정되지 않았습니다", code="oidc_disabled")
    try:
        url, state = await oidc.begin(db, settings, return_to)
    except Exception as e:  # IdP 접속 불가 — 화면으로 돌려보내 실패를 밝힌다
        log.exception("OIDC 로그인 시작 실패")
        raise ProblemError(502, "SSO 서버에 연결할 수 없습니다", code="oidc_unavailable") from e
    response = RedirectResponse(url, status_code=302)
    # IdP 에서 돌아오는 것은 다른 사이트에서 온 최상위 GET 이동이라 SameSite=Lax 쿠키가 실린다.
    response.set_cookie(
        OIDC_STATE_COOKIE,
        state,
        max_age=settings.oidc_login_ttl_seconds,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        path="/",
    )
    return response


@router.get("/callback", response_class=RedirectResponse, status_code=302)
async def oidc_callback(
    request: Request,
    db: Db,
    settings: SettingsDep,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
) -> RedirectResponse:
    failed = RedirectResponse(_front(settings, "/login?error=sso_failed"), status_code=302)
    failed.delete_cookie(OIDC_STATE_COOKIE, path="/")
    bound = request.cookies.get(OIDC_STATE_COOKIE, "")
    reason = error or ("missing code/state" if not code or not state else None)
    if reason is None and not hmac.compare_digest(bound.encode(), (state or "").encode()):
        # 이 브라우저가 시작하지 않은 로그인이다 — state 를 쓰지 않고 거절한다(로그인 CSRF).
        reason = "state not bound to this browser"
    if reason is not None or not code or not state:
        audit.record(
            db,
            audit.LOGIN_FAILED,
            actor_id=None,
            payload={"method": "oidc", "reason": reason},
        )
        return failed
    try:
        done = await oidc.complete(db, settings, code, state)
    except Exception as e:  # 검증 실패든 IdP 응답 이상이든, 어떤 실패도 로그인으로 이어지지 않는다
        # 사유는 로그·감사에만 남긴다. 화면에는 일반 문구 — 검증 단계를 알려 줄 이유가 없다.
        if isinstance(e, oidc.OidcError):
            log.warning("OIDC 로그인 거부: %s", e)
        else:
            log.exception("OIDC 콜백 처리 중 오류")
        await db.rollback()
        audit.record(
            db, audit.LOGIN_FAILED, actor_id=None, payload={"method": "oidc", "reason": str(e)}
        )
        return failed
    issued = await create_session(
        db, done.user, method="oidc", ttl=timedelta(hours=settings.session_ttl_hours)
    )
    audit.record(
        db,
        audit.LOGIN,
        actor_id=done.user.id,
        payload={"method": "oidc", "first_login": done.created},
    )
    response = RedirectResponse(_front(settings, done.return_to), status_code=302)
    response.delete_cookie(OIDC_STATE_COOKIE, path="/")
    set_session_cookie(response, settings, issued)
    return response

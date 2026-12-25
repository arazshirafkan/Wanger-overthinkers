import secrets
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import AfterValidator, BaseModel, Field, SecretStr, StringConstraints

from backend.api.dependencies import (
    AccountDep,
    LimiterDep,
    ServicesDep,
    session_cookie,
)
from backend.api.rate_limit import RateLimiter
from backend.core.config import AppEnv, SignupMode
from backend.core.types import Locale
from backend.infrastructure.persistence.accounts import (
    SESSION_LIFETIME,
    DeactivatedError,
    UsernameTakenError,
)
from backend.modules.safety import SUPPORTED_COUNTRIES
from backend.services import Services

router = APIRouter(prefix="/auth", tags=["auth"])


def _check_password_length(password: SecretStr) -> SecretStr:
    if not 10 <= len(password.get_secret_value()) <= 200:
        raise ValueError("Use 10 to 200 characters")
    return password


# A username, not an email address: nothing here needs to identify a real person.
Username = Annotated[
    str, StringConstraints(strip_whitespace=True, to_lower=True, pattern=r"^[A-Za-z0-9_.-]{3,30}$")
]
NewPassword = Annotated[SecretStr, AfterValidator(_check_password_length)]
AnySecret = Annotated[SecretStr, Field(max_length=200)]


class SignUp(BaseModel):
    username: Username
    password: NewPassword
    locale: Locale = Locale.EN
    country: str | None = None
    is_adult: Literal[True]
    invite_code: AnySecret | None = None


class RecoveryCode(BaseModel):
    recovery_code: str


class SignIn(BaseModel):
    username: Username
    password: AnySecret
    reactivate: bool = False


class Recover(BaseModel):
    username: Username
    recovery_code: AnySecret
    new_password: NewPassword


def _limit_guesses(limiter: RateLimiter, request: Request, username: str) -> None:
    ip = request.client.host if request.client else "unknown"
    limiter.check(f"guess:{ip}", limit=50, seconds=900)
    limiter.check(f"guess:{ip}:{username}", limit=10, seconds=900)
    limiter.check(f"guess:{username}", limit=100, seconds=3600)


def _set_cookie(response: Response, services: Services, token: str) -> None:
    response.set_cookie(
        session_cookie(services.settings),
        token,
        max_age=int(SESSION_LIFETIME.total_seconds()),
        httponly=True,
        secure=services.settings.app_env is AppEnv.PRODUCTION,
        samesite="strict",
    )


def _clear_cookie(response: Response, services: Services) -> None:
    response.delete_cookie(
        session_cookie(services.settings),
        httponly=True,
        secure=services.settings.app_env is AppEnv.PRODUCTION,
        samesite="strict",
    )


@router.post("/sign-up", status_code=201)
async def sign_up(
    body: SignUp, request: Request, response: Response, services: ServicesDep, limiter: LimiterDep
) -> RecoveryCode:
    if body.country is not None and body.country not in SUPPORTED_COUNTRIES:
        raise HTTPException(422, "Unknown country")
    settings = services.settings
    ip = request.client.host if request.client else "unknown"
    limiter.check(f"sign-up:{ip}", limit=20, seconds=3600)
    if settings.signup_mode is SignupMode.CLOSED:
        raise HTTPException(403, "Sign-up is closed")
    if settings.signup_mode is SignupMode.INVITE:
        expected = settings.signup_invite_code.get_secret_value()  # type: ignore[union-attr]
        given = body.invite_code.get_secret_value() if body.invite_code else ""
        if not secrets.compare_digest(given.encode(), expected.encode()):
            raise HTTPException(403, "Wrong invite code")
    try:
        account_id, recovery_code = await services.accounts.sign_up(
            body.username, body.password.get_secret_value(), body.locale, body.country
        )
    except UsernameTakenError:
        raise HTTPException(409, "Username is taken") from None
    _set_cookie(response, services, await services.accounts.sign_in(account_id))
    return RecoveryCode(recovery_code=recovery_code)


@router.post("/sign-in", status_code=204)
async def sign_in(
    body: SignIn, request: Request, response: Response, services: ServicesDep, limiter: LimiterDep
) -> None:
    _limit_guesses(limiter, request, body.username)
    account_id = await services.accounts.check_password(
        body.username, body.password.get_secret_value()
    )
    if account_id is None:
        raise HTTPException(401, "Wrong username or password")
    try:
        token = await services.accounts.sign_in(account_id, reactivate=body.reactivate)
    except DeactivatedError:
        raise HTTPException(409, "Account is deactivated") from None
    _set_cookie(response, services, token)


@router.post("/recover")
async def recover(
    body: Recover, request: Request, services: ServicesDep, limiter: LimiterDep
) -> RecoveryCode:
    _limit_guesses(limiter, request, body.username)
    next_code = await services.accounts.recover(
        body.username, body.recovery_code.get_secret_value(), body.new_password.get_secret_value()
    )
    if next_code is None:
        raise HTTPException(401, "Wrong username or recovery code")
    return RecoveryCode(recovery_code=next_code)


@router.post("/sign-out", status_code=204)
async def sign_out(request: Request, response: Response, services: ServicesDep) -> None:
    if token := request.cookies.get(session_cookie(services.settings)):
        await services.accounts.sign_out(token)
    _clear_cookie(response, services)


@router.post("/sign-out-everywhere", status_code=204)
async def sign_out_everywhere(
    account_id: AccountDep, response: Response, services: ServicesDep
) -> None:
    await services.accounts.sign_out_everywhere(account_id)
    _clear_cookie(response, services)

from typing import Annotated, Literal, Self
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import JSONResponse, PlainTextResponse
from pydantic import BaseModel, Field, model_validator

from backend.api.auth import AnySecret
from backend.api.dependencies import AccountDep, LimiterDep, ServicesDep, session_cookie
from backend.api.rate_limit import RateLimiter
from backend.core.types import Locale
from backend.infrastructure.persistence.companions import claim_checkin, to_settings
from backend.infrastructure.persistence.export import export_account, to_markdown
from backend.infrastructure.persistence.models import Companion, Profile
from backend.modules.companion import checkin_text, is_valid_timezone
from backend.modules.safety import SUPPORTED_COUNTRIES, resources_for
from backend.services import Services

router = APIRouter(tags=["account"])


class ResourceOut(BaseModel):
    name: str
    contact: str


class AiInfo(BaseModel):
    is_language_model: bool
    is_self_hosted: bool


class AccountOut(BaseModel):
    username: str
    locale: Locale
    country: str | None
    telegram_linked: bool
    telegram_available: bool
    ai: AiInfo


class ProfileIn(BaseModel):
    locale: Locale
    country: str | None


class Password(BaseModel):
    password: AnySecret


class TelegramCode(BaseModel):
    code: str
    url: str | None


class CompanionBody(BaseModel):
    enabled: bool
    telegram: bool
    every_days: Annotated[int, Field(ge=1, le=30)]
    from_hour: Annotated[int, Field(ge=0, le=23)]
    to_hour: Annotated[int, Field(ge=1, le=24)]
    timezone: str

    @model_validator(mode="after")
    def _check(self) -> Self:
        if self.from_hour >= self.to_hour:
            raise ValueError("from_hour must be before to_hour")
        if not is_valid_timezone(self.timezone):
            raise ValueError("Unknown timezone")
        return self


class Checkin(BaseModel):
    text: str | None


@router.get("/resources")
async def resources(locale: Locale = Locale.EN, country: str | None = None) -> list[ResourceOut]:
    """Help lines. Public, so they stay reachable without an account."""
    return [ResourceOut(name=r.name, contact=r.contact) for r in resources_for(country, locale)]


@router.get("/countries")
async def countries() -> list[str]:
    return list(SUPPORTED_COUNTRIES)


@router.get("/account")
async def get_account(account_id: AccountDep, services: ServicesDep) -> AccountOut:
    async with services.database.account(account_id) as session:
        profile = await session.get_one(Profile, account_id)
    return AccountOut(
        username=await services.accounts.username(account_id),
        locale=Locale(profile.locale),
        country=profile.country,
        telegram_linked=await services.accounts.is_telegram_linked(account_id),
        telegram_available=services.settings.telegram_bot_token is not None,
        ai=AiInfo(
            is_language_model=services.gateway.capabilities.is_language_model,
            is_self_hosted=services.settings.ai_is_self_hosted,
        ),
    )


@router.put("/account/profile", status_code=204)
async def update_profile(body: ProfileIn, account_id: AccountDep, services: ServicesDep) -> None:
    if body.country is not None and body.country not in SUPPORTED_COUNTRIES:
        raise HTTPException(422, "Unknown country")
    async with services.database.account(account_id) as session:
        profile = await session.get_one(Profile, account_id)
        profile.locale = body.locale
        profile.country = body.country


@router.get("/account/export")
async def export(
    account_id: AccountDep, services: ServicesDep, format: Literal["json", "markdown"] = "json"
) -> Response:
    async with services.database.account(account_id) as session:
        data = await export_account(session, account_id)
    if format == "json":
        response: Response = JSONResponse(data)
    else:
        response = PlainTextResponse(to_markdown(data), media_type="text/markdown")
    name = f"wanger-overthinkers.{'json' if format == 'json' else 'md'}"
    response.headers["Content-Disposition"] = f'attachment; filename="{name}"'
    return response


async def _require_password(
    services: Services, limiter: RateLimiter, account_id: UUID, body: Password
) -> None:
    limiter.check(f"confirm:{account_id}", limit=10, seconds=900)
    username = await services.accounts.username(account_id)
    if not await services.accounts.check_password(username, body.password.get_secret_value()):
        raise HTTPException(403, "Wrong password")


@router.post("/account/deactivate", status_code=204)
async def deactivate(
    body: Password,
    account_id: AccountDep,
    services: ServicesDep,
    limiter: LimiterDep,
    response: Response,
) -> None:
    await _require_password(services, limiter, account_id, body)
    await services.accounts.deactivate(account_id)
    response.delete_cookie(session_cookie(services.settings))


@router.post("/account/delete", status_code=204)
async def delete_account(
    body: Password,
    account_id: AccountDep,
    services: ServicesDep,
    limiter: LimiterDep,
    response: Response,
) -> None:
    await _require_password(services, limiter, account_id, body)
    await services.accounts.delete(account_id)
    response.delete_cookie(session_cookie(services.settings))


@router.post("/account/telegram")
async def create_telegram_code(account_id: AccountDep, services: ServicesDep) -> TelegramCode:
    if services.settings.telegram_bot_token is None:
        raise HTTPException(409, "Telegram is not configured")
    code = await services.accounts.create_telegram_code(account_id)
    bot = services.settings.telegram_bot_username
    return TelegramCode(code=code, url=f"https://t.me/{bot}?start={code}" if bot else None)


@router.delete("/account/telegram", status_code=204)
async def unlink_telegram(account_id: AccountDep, services: ServicesDep) -> None:
    await services.accounts.unlink_telegram(account_id)


@router.get("/companion")
async def get_companion(account_id: AccountDep, services: ServicesDep) -> CompanionBody:
    async with services.database.account(account_id) as session:
        settings = to_settings(await session.get(Companion, account_id))
    return CompanionBody.model_validate(settings, from_attributes=True)


@router.put("/companion", status_code=204)
async def set_companion(body: CompanionBody, account_id: AccountDep, services: ServicesDep) -> None:
    async with services.database.account(account_id) as session:
        row = await session.get(Companion, account_id, with_for_update=True)
        if row is None:
            session.add(Companion(account_id=account_id, **body.model_dump()))
        else:
            for name, value in body.model_dump().items():
                setattr(row, name, value)


@router.post("/companion/check-in")
async def check_in(request: Request, account_id: AccountDep, services: ServicesDep) -> Checkin:
    """The question to show when the app opens, or null when none is due."""
    now = services.now()
    async with services.database.account(account_id) as session:
        if not await claim_checkin(session, account_id, now):
            return Checkin(text=None)
        profile = await session.get_one(Profile, account_id)
        return Checkin(text=checkin_text(Locale(profile.locale), now))

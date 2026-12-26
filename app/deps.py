"""Dependências do FastAPI: sessão do banco, configuração, usuário logado e data de hoje."""

from collections.abc import Iterator
from datetime import date, datetime
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.config import Settings
from app.ipguard import parse_ip, rate_key
from app.models import User
from app.security import read_access_token

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/token")
optional_oauth2 = OAuth2PasswordBearer(tokenUrl="/auth/token", auto_error=False)


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_db(request: Request) -> Iterator[Session]:
    """Uma sessão por requisição: confirma no fim, ou desfaz tudo se algo falhar."""
    session: Session = request.app.state.session_factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def get_today(settings: Annotated[Settings, Depends(get_settings)]) -> date:
    """A data de hoje no fuso da aplicação. Os testes substituem por uma data fixa."""
    return datetime.now(ZoneInfo(settings.timezone)).date()


def client_ip(request: Request) -> str:
    """O IP de quem está acessando (veja `client_ip_headers` na configuração)."""
    for header in request.app.state.settings.client_ip_headers:
        value = request.headers.get(header)
        if value:
            return value.split(",")[0].strip()
    return request.client.host if request.client else ""


def ip_key(request: Request) -> str:
    """O endereço que conta as tentativas (no IPv6, a rede /64 da casa toda)."""
    ip = parse_ip(client_ip(request))
    return rate_key(ip) if ip else "-"


def is_https(request: Request) -> bool:
    return request.url.scheme == "https" or request.headers.get("x-forwarded-proto") == "https"


def limit_attempts(request: Request, key: str, max_attempts: int) -> None:
    """Conta uma tentativa e recusa (429) quando passa do limite."""
    wait = request.app.state.login_limiter.attempt(key, max_attempts)
    if wait is not None:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            f"Muitas tentativas. Tente de novo em {wait} segundos.",
            headers={"Retry-After": str(wait)},
        )


SessionDep = Annotated[Session, Depends(get_db)]
SettingsDep = Annotated[Settings, Depends(get_settings)]
TodayDep = Annotated[date, Depends(get_today)]


def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)], db: SessionDep, settings: SettingsDep
) -> User:
    user_id = read_access_token(token, settings.secret_key)
    user = db.get(User, user_id) if user_id is not None else None
    if user is None:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Sua sessão expirou. Entre novamente.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def get_optional_user(
    token: Annotated[str | None, Depends(optional_oauth2)], db: SessionDep, settings: SettingsDep
) -> User | None:
    """Páginas públicas que mudam um pouco para quem entrou (ex.: o coração já marcado)."""
    if not token:
        return None
    user_id = read_access_token(token, settings.secret_key)
    return db.get(User, user_id) if user_id is not None else None


MaybeUser = Annotated[User | None, Depends(get_optional_user)]


def get_owner(user: CurrentUser) -> User:
    if not user.is_owner:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Área restrita à administração do site.")
    return user


OwnerUser = Annotated[User, Depends(get_owner)]

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import JSONResponse
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app import legal
from app.config import Settings
from app.deps import CurrentUser, SessionDep, SettingsDep, client_ip
from app.ipguard import parse_ip, rate_key
from app.models import Role, User, utcnow
from app.schemas import (
    DeleteAccount,
    ErrorResponse,
    PasswordChange,
    Token,
    UserCreate,
    UserOut,
    UserUpdate,
)
from app.security import create_access_token, hash_password, password_stamp, verify_password

router = APIRouter(prefix="/auth", tags=["Conta"])


def _ip_key(request: Request) -> str:
    """No IPv6 conta o bloco /64 (uma pessoa tem milhões de endereços), como a barreira por IP."""
    ip = client_ip(request)
    parsed = parse_ip(ip) if ip else None
    return rate_key(parsed) if parsed else (ip or "-")


def _limit(request: Request, key: str, max_attempts: int) -> None:
    """Conta uma tentativa e recusa (429) quando passa do limite."""
    wait = request.app.state.login_limiter.attempt(key, max_attempts)
    if wait is not None:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            f"Muitas tentativas. Tente de novo em {wait} segundos.",
            headers={"Retry-After": str(wait)},
        )


REGISTER_PER_HOUR = 5  # contas novas por conexão, por hora
EMAIL_TAKEN = "Já existe uma conta com este e-mail. Use a opção Entrar."


@router.post(
    "/register",
    response_model=UserOut,
    status_code=status.HTTP_201_CREATED,
    summary="Cria a conta de um cliente",
    responses={
        409: {"model": ErrorResponse, "description": "E-mail já cadastrado."},
        429: {"model": ErrorResponse, "description": "Muitos cadastros seguidos."},
    },
)
def register(data: UserCreate, request: Request, db: SessionDep, settings: SettingsDep) -> User:
    limiter = request.app.state.register_limiter
    key = f"cadastro|{_ip_key(request)}"
    if limiter.attempt(key, REGISTER_PER_HOUR) is not None:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Muitas contas criadas a partir desta conexão. Tente de novo mais tarde.",
        )
    if db.scalar(select(User.id).where(User.email == data.email)) is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, EMAIL_TAKEN)
    user = User(
        name=data.name,
        email=data.email,
        phone=data.phone,
        city=data.city,
        role=Role.CLIENT,  # a conta da administração nunca nasce por aqui
        terms_accepted_at=utcnow(),
        terms_version=legal.TERMS_VERSION,
        marketing_consent=data.marketing_consent,
        marketing_consent_at=utcnow() if data.marketing_consent else None,
        password_hash=hash_password(data.password, settings.password_iterations),
    )
    db.add(user)
    try:
        db.flush()
    except IntegrityError as exc:  # duas contas iguais criadas ao mesmo tempo
        raise HTTPException(status.HTTP_409_CONFLICT, EMAIL_TAKEN) from exc
    return user


@router.post(
    "/token",
    response_model=Token,
    summary="Entra e recebe o token de acesso",
    description="Formulário OAuth2: no campo `username`, informe o **e-mail**.",
    responses={
        401: {"model": ErrorResponse, "description": "E-mail ou senha incorretos."},
        429: {"model": ErrorResponse, "description": "Muitas tentativas seguidas."},
    },
)
def login(
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
    request: Request,
    db: SessionDep,
    settings: SettingsDep,
) -> Token:
    email = form.username.strip().lower()
    limiter = request.app.state.login_limiter
    ip = client_ip(request)
    address = f"ip|{_ip_key(request)}"  # uma conexão não testa a mesma senha em várias contas
    key = f"{address}|{email}"
    _limit(request, address, settings.ip_max_attempts)
    _limit(request, key, settings.login_max_attempts)

    user = db.scalar(select(User).where(User.email == email))
    # Sem usuário, compara com um hash qualquer mesmo assim: o tempo de resposta
    # não revela se o e-mail tem conta.
    stored = user.password_hash if user else request.app.state.dummy_hash
    # A verificação da senha é lenta de propósito: solta a conexão do banco antes, para que
    # muitos logins ao mesmo tempo não esgotem o pool e derrubem o site com erro 500.
    db.expunge_all()
    db.close()
    if not verify_password(form.password, stored) or user is None:
        guard = getattr(request.app.state, "ipguard", None)
        if guard:
            guard.strike(parse_ip(ip))  # senhas erradas de VPN/fora do Brasil contam como suspeita
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "E-mail ou senha incorretos.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    limiter.reset(key)
    limiter.forgive(address)
    return new_token(user, settings)


def new_token(user: User, settings: Settings) -> Token:
    stamp = password_stamp(user.password_hash)
    token = create_access_token(user.id, settings.secret_key, settings.token_minutes, stamp)
    return Token(access_token=token, expires_in=settings.token_minutes * 60)


@router.get("/me", response_model=UserOut, summary="Dados da conta logada")
def me(user: CurrentUser) -> User:
    return user


@router.patch("/me", response_model=UserOut, summary="Atualiza nome, telefone ou cidade")
def update_me(data: UserUpdate, user: CurrentUser) -> User:
    for field, value in data.model_dump(exclude_unset=True).items():
        if value is None and field != "phone":
            continue
        if field == "marketing_consent":
            user.marketing_consent_at = utcnow()  # guarda quando a escolha foi feita
        setattr(user, field, value)
    return user


@router.get("/me/export", summary="Baixa todos os dados que o site guarda sobre a conta")
def export_me(user: CurrentUser, db: SessionDep) -> JSONResponse:
    return JSONResponse(
        legal.export_user(db, user),
        headers={"Content-Disposition": 'attachment; filename="meus-dados.json"'},
    )


@router.post(
    "/me/delete",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Exclui a conta e os dados ligados a ela",
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
)
def delete_me(data: DeleteAccount, user: CurrentUser, db: SessionDep) -> None:
    if user.role == Role.OWNER:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "A conta da administração não é excluída por aqui."
        )
    if not verify_password(data.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Senha incorreta.")
    legal.delete_user(db, user)


@router.post(
    "/me/password",
    response_model=Token,
    summary="Troca a senha (os outros aparelhos saem da conta)",
    responses={
        400: {"model": ErrorResponse, "description": "Senha atual incorreta."},
        429: {"model": ErrorResponse, "description": "Muitas tentativas seguidas."},
    },
)
def change_password(
    data: PasswordChange, user: CurrentUser, request: Request, settings: SettingsDep
) -> Token:
    limiter = request.app.state.login_limiter
    key = f"senha|{user.id}"  # com um token roubado, ninguém fica chutando a senha atual
    _limit(request, key, settings.login_max_attempts)
    if not verify_password(data.current_password, user.password_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "A senha atual não confere.")
    limiter.reset(key)
    user.password_hash = hash_password(data.new_password, settings.password_iterations)
    return new_token(user, settings)  # este aparelho continua conectado

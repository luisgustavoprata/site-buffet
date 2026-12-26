"""Esqueci a senha: um link por e-mail, que vale 30 minutos e uma vez só.

O link usa o PUBLIC_URL do `.env`, nunca o cabeçalho Host (que o visitante escolhe), e leva o código
depois do "#", parte do endereço que o navegador não manda a servidor nenhum.
"""

import logging
import secrets
import smtplib
import ssl
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from email.message import EmailMessage
from email.utils import formataddr, formatdate, make_msgid
from hashlib import sha256

from sqlalchemy import delete, select
from sqlalchemy.orm import Session, sessionmaker

from app.config import LOCAL_HOSTS, Settings
from app.models import PasswordReset, User, utcnow
from app.security import hash_password
from app.services import get_site

log = logging.getLogger(__name__)

VALID_FOR = timedelta(minutes=30)
TIMEOUT = 15  # segundos

# Fila própria: a resposta do site não espera nem consulta nada, então o tempo dela não revela se o
# e-mail tem conta.
worker = ThreadPoolExecutor(1, thread_name_prefix="email")

TEXT = """Olá!

Recebemos um pedido para trocar a senha da sua conta no site da {business}. Para criar uma senha \
nova, abra este endereço:

{link}

O link vale por 30 minutos e funciona uma vez só. Se não foi você que pediu, ignore este e-mail: a \
sua senha continua a mesma.
"""


def _digest(token: str) -> str:
    return sha256(token.encode()).hexdigest()  # o código já é aleatório: não precisa de sal


def send_link(sessions: sessionmaker, settings: Settings, email: str) -> None:
    """Roda na fila. Sem conta com este e-mail, não faz nada."""
    try:
        with sessions.begin() as db:
            db.execute(delete(PasswordReset).where(PasswordReset.expires_at <= utcnow()))
            user_id = db.scalar(select(User.id).where(User.email == email))
            if user_id is None:
                return
            token = secrets.token_urlsafe(32)
            db.add(
                PasswordReset(
                    user_id=user_id, token_hash=_digest(token), expires_at=utcnow() + VALID_FOR
                )
            )
            business = " ".join(get_site(db).business_name.split())
        link = f"{settings.public_url}/#/nova-senha?codigo={token}"
        _send(settings, email, business, TEXT.format(business=business, link=link))
    except Exception as exc:  # só o tipo: a mensagem do erro pode trazer o endereço da pessoa
        log.error("O e-mail de nova senha não foi enviado (%s)", type(exc).__name__)


def _send(settings: Settings, to: str, business: str, text: str) -> None:
    message = EmailMessage()
    message["Subject"] = "Crie uma senha nova"
    message["From"] = formataddr((business, settings.smtp_from))
    message["To"] = to
    message["Date"] = formatdate()
    message["Message-ID"] = make_msgid(domain=settings.smtp_from.rpartition("@")[2])
    message["Auto-Submitted"] = "auto-generated"
    message.set_content(text)
    context = ssl.create_default_context()
    host, port = settings.smtp_host, settings.smtp_port
    if port == 465:
        server = smtplib.SMTP_SSL(host, port, timeout=TIMEOUT, context=context)
    else:
        server = smtplib.SMTP(host, port, timeout=TIMEOUT)
    with server:
        if port != 465 and host not in LOCAL_HOSTS:
            server.starttls(context=context)  # sem criptografia, o envio para aqui
        if settings.smtp_user:
            server.login(settings.smtp_user, settings.smtp_password)
        server.send_message(message)


def use_token(db: Session, token: str) -> User | None:
    """O dono do código. Conferir e gastar é um comando só: dois usos juntos não passam."""
    user_id = db.scalar(
        delete(PasswordReset)
        .where(PasswordReset.token_hash == _digest(token), PasswordReset.expires_at > utcnow())
        .returning(PasswordReset.user_id)
    )
    return db.get(User, user_id) if user_id else None


def set_password(db: Session, user: User, password: str, settings: Settings) -> None:
    """Senha nova: quem estava conectado sai (a marca no token muda) e os links pendentes caem."""
    user.password_hash = hash_password(password, settings.password_iterations)
    db.execute(delete(PasswordReset).where(PasswordReset.user_id == user.id))

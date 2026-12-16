"""Configuração lida de variáveis de ambiente (veja `.env.example`)."""

import os
from dataclasses import dataclass

DEV_SECRET_KEY = "chave-de-desenvolvimento-troque-em-producao"


def _bool(value: str | None, default: bool) -> bool:
    if value is None or value == "":
        return default
    return value.strip().lower() in {"1", "true", "yes", "sim", "on"}


def normalize_database_url(url: str) -> str:
    """O Render entrega `postgres://`; o SQLAlchemy usa o driver psycopg 3."""
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url.removeprefix(prefix)
    return url


@dataclass(frozen=True)
class Settings:
    database_url: str = "sqlite:///./buffet.db"
    secret_key: str = DEV_SECRET_KEY
    token_minutes: int = 60 * 24 * 7  # uma semana: o cliente volta para ver a resposta
    timezone: str = "America/Sao_Paulo"
    seed_demo: bool = False
    # Conta da dona do buffet, criada (ou atualizada) ao iniciar o servidor.
    owner_email: str = ""
    owner_password: str = ""
    owner_name: str = "Administração"
    password_iterations: int = 600_000
    login_max_attempts: int = 5
    login_window_seconds: int = 300
    max_upload_mb: int = 10
    environment: str = "development"
    # Notificações: quantas por dia (0 desliga) e a janela de horário (Brasília).
    push_per_day: int = 2
    push_start_hour: int = 7
    push_end_hour: int = 19  # nenhuma notificação a partir deste horário
    push_timezone: str = "America/Sao_Paulo"
    push_scheduler: bool = True  # verificação automática em segundo plano
    public_url: str = (
        ""  # endereço público do site (links de compartilhamento); vazio usa o da requisição
    )
    # Prazos de retenção, em meses (0 desliga a regra). Veja a política de privacidade.
    retention_declined_months: int = 12  # pedidos que não fecharam
    reminder_days: int = 3  # lembra o cliente de uma proposta sem resposta (0 desliga)
    retention_closed_months: int = 60  # pedidos fechados: o prazo fiscal e do CDC
    retention_idle_account_months: int = 24  # contas que nunca pediram orçamento nem comentaram
    push_subject: str = "mailto:contato@brunoisegastronomia.com.br"
    vapid_private_key: str = ""  # vazio: o site gera uma e guarda no banco
    # Barreira por IP (VPN, fora do Brasil, excesso de pedidos). Veja app/ipguard.py.
    ipguard_enabled: bool = True
    ipguard_refresh: bool = True  # baixa as listas atualizadas ao iniciar e todo dia
    ipguard_country_sources: str | None = None  # URLs ou arquivos, separados por vírgula
    ipguard_vpn_sources: str | None = None
    # Cabeçalhos com o IP real do visitante. No Render, quem preenche é a Cloudflare na
    # entrada (o visitante não consegue falsificar); o X-Forwarded-For pode ser forjado.
    client_ip_headers: tuple[str, ...] = ("cf-connecting-ip", "true-client-ip")

    @classmethod
    def from_env(cls) -> "Settings":
        env = os.environ
        settings = cls(
            database_url=normalize_database_url(env.get("DATABASE_URL") or cls.database_url),
            secret_key=env.get("SECRET_KEY") or DEV_SECRET_KEY,
            token_minutes=int(env.get("TOKEN_MINUTES") or cls.token_minutes),
            timezone=env.get("APP_TIMEZONE") or cls.timezone,
            seed_demo=_bool(env.get("SEED_DEMO"), False),
            owner_email=(env.get("OWNER_EMAIL") or "").strip().lower(),
            owner_password=env.get("OWNER_PASSWORD") or "",
            owner_name=env.get("OWNER_NAME") or cls.owner_name,
            password_iterations=int(env.get("PASSWORD_ITERATIONS") or 600_000),
            login_max_attempts=int(env.get("LOGIN_MAX_ATTEMPTS") or 5),
            login_window_seconds=int(env.get("LOGIN_WINDOW_SECONDS") or 300),
            max_upload_mb=int(env.get("MAX_UPLOAD_MB") or 10),
            environment=env.get("ENVIRONMENT") or "development",
            push_per_day=int(env.get("PUSH_PER_DAY") or cls.push_per_day),
            push_start_hour=int(env.get("PUSH_START_HOUR") or cls.push_start_hour),
            push_end_hour=int(env.get("PUSH_END_HOUR") or cls.push_end_hour),
            push_scheduler=_bool(env.get("PUSH_SCHEDULER"), True),
            public_url=(env.get("PUBLIC_URL") or "").rstrip("/"),
            retention_declined_months=int(env.get("RETENTION_DECLINED_MONTHS") or 12),
            reminder_days=int(env.get("REMINDER_DAYS") or 3),
            retention_closed_months=int(env.get("RETENTION_CLOSED_MONTHS") or 60),
            retention_idle_account_months=int(env.get("RETENTION_IDLE_ACCOUNT_MONTHS") or 24),
            push_subject=env.get("PUSH_SUBJECT") or cls.push_subject,
            vapid_private_key=env.get("VAPID_PRIVATE_KEY") or "",
            ipguard_enabled=_bool(env.get("IPGUARD_ENABLED"), True),
            ipguard_refresh=_bool(env.get("IPGUARD_REFRESH"), True),
            ipguard_country_sources=env.get("IPGUARD_COUNTRY_SOURCES"),
            ipguard_vpn_sources=env.get("IPGUARD_VPN_SOURCES"),
            client_ip_headers=tuple(
                h.strip().lower()
                for h in (env.get("CLIENT_IP_HEADERS") or "cf-connecting-ip,true-client-ip").split(
                    ","
                )
                if h.strip()
            ),
        )
        if not 0 <= settings.push_start_hour < settings.push_end_hour <= 24:
            raise RuntimeError("PUSH_START_HOUR precisa ser menor que PUSH_END_HOUR.")
        if settings.environment == "production" and settings.secret_key == DEV_SECRET_KEY:
            raise RuntimeError("Defina SECRET_KEY em produção.")
        if settings.seed_demo and not settings.database_url.startswith("sqlite"):
            # A demonstração tem uma administração com senha pública: nunca no banco de verdade.
            raise RuntimeError("SEED_DEMO só pode ser usado com SQLite (a demonstração).")
        if settings.owner_password and len(settings.owner_password) < 8:
            raise RuntimeError("OWNER_PASSWORD precisa ter pelo menos 8 caracteres.")
        return settings

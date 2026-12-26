"""Conta da administração e conteúdo de demonstração.

- `ensure_owner`: cria a conta da dona do buffet a partir de OWNER_EMAIL e OWNER_PASSWORD.
- `seed_demo`: preenche um site de exemplo (textos, ilustrações, portfólio, um cliente e uma
  conversa) para quem quer conhecer o projeto. Só roda com o banco vazio.
"""

import json
from datetime import date, timedelta
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.images import process_upload
from app.models import (
    BioPhoto,
    Event,
    EventComment,
    EventLike,
    EventPhoto,
    Image,
    Message,
    Quote,
    QuoteStatus,
    Role,
    SiteContent,
    StockItem,
    User,
)
from app.security import hash_password, verify_password
from app.services import SITE_ID

DEMO_DIR = Path(__file__).parent / "demo"
DEMO_OWNER = ("helena@buffet.dev", "demo12345")
DEMO_CLIENT = ("marcos@cliente.dev", "demo12345")


def ensure_owner(db: Session, settings: Settings) -> None:
    if not (settings.owner_email and settings.owner_password):
        return
    user = db.scalar(select(User).where(User.email == settings.owner_email))
    if user is None:
        hashed = hash_password(settings.owner_password, settings.password_iterations)
        db.add(
            User(
                name=settings.owner_name,
                email=settings.owner_email,
                role=Role.OWNER,
                password_hash=hashed,
                owner_env_hash=hashed,
            )
        )
    else:
        if user.owner_env_hash is None or not verify_password(
            settings.owner_password, user.owner_env_hash
        ):
            # OWNER_PASSWORD novo (ou uma conta de cliente com este e-mail): a senha passa a
            # ser a do Render, nunca a que alguém escolheu ao se cadastrar.
            hashed = hash_password(settings.owner_password, settings.password_iterations)
            user.password_hash = hashed
            user.owner_env_hash = hashed
        user.role = Role.OWNER
    # Trocou o OWNER_EMAIL: a conta antiga deixa de ser administração.
    others = select(User).where(
        User.role == Role.OWNER,
        User.email != settings.owner_email,
        User.email != DEMO_OWNER[0],  # a demonstração cuida da conta de exemplo
    )
    for other in db.scalars(others).all():
        other.role = Role.CLIENT


def remove_demo_accounts(db: Session, settings: Settings) -> None:
    """Sem SEED_DEMO, as contas de exemplo (senha pública) não podem continuar entrando.

    Os textos, fotos e eventos ficam; só saem as contas e o que é delas (a conversa de exemplo).
    """
    emails = [email for email, _ in (DEMO_OWNER, DEMO_CLIENT) if email != settings.owner_email]
    for user in db.scalars(select(User).where(User.email.in_(emails))).all():
        db.delete(user)


def _image(db: Session, name: str) -> int:
    processed = process_upload((DEMO_DIR / f"{name}.jpg").read_bytes())
    image = Image(
        data=processed.data,
        content_type=processed.content_type,
        width=processed.width,
        height=processed.height,
    )
    db.add(image)
    db.flush()
    return image.id


# Textos de exemplo. Nome, marca e a história da chef Grazi são da Brunoise Gastronomia; a
# história do nome e os eventos são ilustrativos e devem ser trocados pela dona no painel.
DEMO_TEXTS = {
    "business_name": "Brunoise Gastronomia",
    "tagline": "Gastronomia para os dias mais importantes",
    "hero_title": "Cada detalhe feito com cuidado, cada sabor pensado para você.",
    "hero_text": (
        "Casamentos, aniversários e eventos de empresa com cardápio feito sob medida, "
        "do primeiro canapé ao último cafezinho."
    ),
    "owner_name": "Gracielle Cardoso",
    "owner_role": "Chef de cozinha",
    "bio": (
        "Natural de Rio Verde-GO, Grazi cresceu em meio à simplicidade e desafios, mas com "
        "um grande sonho: ser chef de cozinha.\n\n"
        "Inspirada pelas deliciosas receitas caseiras da mãe e das avós, ela venceu "
        "obstáculos, formou-se em Gastronomia e hoje compartilha sua paixão através de "
        "pratos que unem sabor, tradição e requinte."
    ),
    "history_title": "Por que Brunoise?",
    "history": (
        "Brunoise é um dos cortes mais delicados da cozinha francesa: legumes em cubinhos de "
        "poucos milímetros, todos do mesmo tamanho. É um corte que não aceita pressa e pede "
        "técnica, paciência e atenção a cada pedaço.\n\n"
        "Foi esse cuidado que escolhemos como nome. Cada evento é preparado do mesmo jeito: "
        "ouvindo você, montando o cardápio junto e cuidando de cada detalhe, da montagem da "
        "mesa ao último prato servido."
    ),
    "founded_year": None,
    "city": "Rio Verde - GO",
    "phone": "(64) 98113-1047",
    "email": "brunoiseoficial@gmail.com",
    "instagram": "brunoisegastronomia_buffet",
    "quick_replies": [
        {
            "title": "Pedir detalhes",
            "text": "Olá! Obrigada pelo contato. Para montar o orçamento, me conte: o horário do "
            "evento, se o local já está definido e se há convidados com restrição alimentar.",
        },
        {
            "title": "Data disponível",
            "text": "Boa notícia: a sua data está disponível! Posso te enviar uma proposta de "
            "cardápio e valores ainda hoje.",
        },
        {
            "title": "Marcar degustação",
            "text": "Que tal marcarmos uma degustação? Assim você prova os pratos e ajustamos o "
            "cardápio. Qual dia e horário ficam bons para você?",
        },
    ],
    "faq": [
        {
            "question": "Com quanto tempo de antecedência devo reservar?",
            "answer": "Para casamentos e festas grandes, o ideal é de 4 a 6 meses. Eventos menores "
            "costumam dar certo com 30 dias. Pergunte pela sua data: às vezes ainda há vaga.",
        },
        {
            "question": "Vocês atendem fora da cidade?",
            "answer": "Sim. Atendemos a cidade e a região; para locais mais distantes, o "
            "deslocamento da equipe entra no orçamento.",
        },
        {
            "question": "Dá para fazer uma degustação?",
            "answer": "Sim. Depois de fechar o cardápio, marcamos uma degustação para você provar "
            "e ajustar os pratos.",
        },
        {
            "question": "Existe um número mínimo de convidados?",
            "answer": "Atendemos a partir de 30 convidados. Para grupos menores, conte sobre o "
            "evento que a gente vê o que é possível.",
        },
    ],
    "testimonials": [
        {
            "name": "Júlia e Rafael",
            "event": "Casamento",
            "text": "Os convidados até hoje falam do risoto. Tudo chegou quentinho, no horário, e "
            "a equipe foi um carinho com a gente do começo ao fim.",
        },
        {
            "name": "Marina S.",
            "event": "15 anos da filha",
            "text": "Ela ouviu tudo o que a Lara queria e transformou em cardápio. Mesa linda e "
            "comida melhor ainda.",
        },
        {
            "name": "Ricardo P.",
            "event": "Evento de empresa",
            "text": "Coquetel impecável para 90 pessoas. Organização e pontualidade que fazem "
            "diferença num evento corporativo.",
        },
    ],
    "included": [
        {"title": "Cardápio sob medida", "text": "Montado com você, provado na degustação."},
        {"title": "Equipe de serviço", "text": "Garçons e copeiros uniformizados durante a festa."},
        {"title": "Louças e talheres", "text": "Pratos, copos, talheres e utensílios de serviço."},
        {"title": "Montagem da mesa", "text": "Mesa posta e decoração do buffet e dos doces."},
    ],
}
OLD_DEMO_NAME = "Buffet Alecrim"

# Suba este número sempre que mudar DEMO_TEXTS ou uma foto em app/demo/: o site de demonstração
# já publicado (banco de dados permanente, sobrevive a cada novo deploy) recebe a atualização na
# próxima vez que o servidor subir. Sem isso, o texto e as fotos do primeiro deploy ficariam
# congelados para sempre, porque seed_demo só roda de verdade uma vez, no banco vazio.
DEMO_SEED_VERSION = 2


def _refresh_demo_content(db: Session) -> None:
    """Atualiza textos e fotos do site de demonstração para a versão atual do código.

    Preserva tudo o que não é texto/foto padrão: eventos, estoque, pedidos e conversas de teste
    continuam do jeito que estavam. Não roda se o site já foi promovido a produção de verdade
    (SEED_DEMO desligado): nesse caso seed_demo nem chama esta função.

    shortcut: isto sobrescreve texto/fotos sem checar se alguém editou pelo painel depois do
    último deploy (fase de demonstração, sem conteúdo real ainda). Antes do lançamento de
    verdade, troque por uma comparação com os valores antigos, como `_refresh_old_demo` fazia.
    """
    site = db.get(SiteContent, SITE_ID)
    if site is None:
        return
    # a marca antiga some mesmo que a versão pareça em dia (ex.: alguém testou renomear pelo painel)
    if site.demo_seed_version >= DEMO_SEED_VERSION and site.business_name != OLD_DEMO_NAME:
        return
    for field, value in DEMO_TEXTS.items():
        setattr(site, field, value)
    site.hero_image_id = _image(db, "capa-banquete")
    site.owner_image_id = _image(db, "retrato-chef")
    site.history_image_id = _image(db, "historia-cozinha")
    site.demo_seed_version = DEMO_SEED_VERSION


def _site_is_blank(db: Session) -> bool:
    """Sem textos, fotos nem eventos: só o conteúdo padrão criado na primeira visita."""
    site = db.get(SiteContent, SITE_ID)
    if site is None:
        return True
    filled = (
        site.bio
        or site.history
        or site.hero_image_id
        or site.owner_image_id
        or site.history_image_id
    )
    return not filled and db.scalar(select(Event.id).limit(1)) is None


def seed_demo(db: Session, today: date, iterations: int) -> None:
    if db.scalar(select(User.id).where(User.email == DEMO_OWNER[0])) is not None:
        _refresh_demo_content(db)
        _demo_reactions(db)
        _demo_gestao(db)
        return  # a demonstração já existe: reiniciar o servidor não duplica nada
    if not _site_is_blank(db):
        return  # o site já tem conteúdo de verdade: a demonstração não apaga nada
    blank = db.get(SiteContent, SITE_ID)
    if blank is not None:
        db.delete(blank)  # o site foi aberto antes de ligar SEED_DEMO
        db.flush()

    owner = User(
        name="Helena Duarte",
        email=DEMO_OWNER[0],
        role=Role.OWNER,
        password_hash=hash_password(DEMO_OWNER[1], iterations),
    )
    client = User(
        name="Marcos Oliveira",
        email=DEMO_CLIENT[0],
        phone="(19) 98877-6655",
        city="Campinas, SP",
        role=Role.CLIENT,
        password_hash=hash_password(DEMO_CLIENT[1], iterations),
    )
    db.add_all([owner, client])

    db.add(
        SiteContent(
            id=SITE_ID,
            **DEMO_TEXTS,
            hero_image_id=_image(db, "capa-banquete"),
            owner_image_id=_image(db, "retrato-chef"),
            history_image_id=_image(db, "historia-cozinha"),
            demo_seed_version=DEMO_SEED_VERSION,
        )
    )
    db.add_all(
        [
            BioPhoto(image_id=_image(db, "mesa-posta"), position=1),
            BioPhoto(image_id=_image(db, "evento-coquetel"), position=2),
        ]
    )

    events = [
        (
            "Casamento de Júlia e Rafael",
            "Casamento",
            40,
            180,
            "Chácara em Valinhos, SP",
            "Jantar em quatro tempos com risoto de cogumelos, filé ao molho de vinho e mesa de "
            "doces finos. Bolo de três andares com flores naturais.",
            ["evento-casamento", "mesa-posta", "capa-banquete"],
        ),
        (
            "Coquetel de lançamento",
            "Corporativo",
            75,
            90,
            "Escritório no centro de Campinas",
            "Coquetel volante com 14 tipos de canapés, drinks sem álcool e estação de cafés.",
            ["evento-coquetel", "evento-corporativo"],
        ),
        (
            "15 anos da Lara",
            "15 anos",
            110,
            150,
            "Salão de festas em Campinas",
            "Noite em tons de lilás, buffet completo, mesa de doces e bolo cenográfico.",
            ["evento-15-anos"],
        ),
        (
            "Aniversário de 60 anos do seu Antônio",
            "Aniversário",
            150,
            70,
            "Casa da família, em Sousas",
            "Almoço de família com feijoada completa, caipirinhas e bolo de nozes da receita da "
            "casa.",
            ["evento-aniversario"],
        ),
        (
            "Café da manhã de convenção",
            "Corporativo",
            200,
            250,
            "Centro de convenções",
            "Café da manhã para 250 pessoas, com pães de fermentação natural, frutas, "
            "tapiocas feitas na hora e café especial.",
            ["evento-corporativo"],
        ),
    ]
    for title, kind, days_ago, guests, location, description, photos in events:
        event = Event(
            title=title,
            event_type=kind,
            event_date=today - timedelta(days=days_ago),
            guests=guests,
            location=location,
            description=description,
        )
        event.photos = [
            EventPhoto(image_id=_image(db, name), position=n) for n, name in enumerate(photos)
        ]
        db.add(event)

    db.flush()
    quote = Quote(
        client_id=client.id,
        event_type="Aniversário",
        event_date=today + timedelta(days=45),
        guests=80,
        location="Salão do condomínio, Campinas",
        budget="R$ 10 a 20 mil",
        details="Festa de 40 anos da minha esposa, surpresa. Ela adora comida italiana.",
        status=QuoteStatus.TALKING,
    )
    db.add(quote)
    db.flush()
    conversation = [
        (
            False,
            "Oi, Helena! Vi o portfólio e adorei o casamento da Júlia. Vocês fazem massas na hora?",
        ),
        (
            True,
            "Olá, Marcos! Que bom que gostou. Fazemos sim: temos uma estação de massas "
            "com três molhos, montada na frente dos convidados. Combina muito com festa "
            "surpresa.",
        ),
        (
            True,
            "Para 80 pessoas, consigo te mandar duas opções de cardápio até amanhã. O "
            "salão tem cozinha de apoio?",
        ),
    ]
    for from_owner, body in conversation:
        db.add(
            Message(
                quote_id=quote.id,
                sender_id=owner.id if from_owner else client.id,
                from_owner=from_owner,
                body=body,
            )
        )
    db.flush()
    first = db.scalar(select(Message.id).where(Message.quote_id == quote.id).order_by(Message.id))
    quote.client_read_id = first  # as duas respostas da Helena aparecem como novas
    quote.owner_read_id = first + 2
    _demo_reactions(db)
    _demo_gestao(db)


def _demo_reactions(db: Session) -> None:
    """Um coração e uma conversa nos comentários, para mostrar como a seção funciona."""
    if db.scalar(select(EventComment.id).limit(1)) is not None:
        return
    owner = db.scalar(select(User).where(User.email == DEMO_OWNER[0]))
    client = db.scalar(select(User).where(User.email == DEMO_CLIENT[0]))
    wedding = db.scalar(select(Event).where(Event.title == "Casamento de Júlia e Rafael"))
    if not (owner and client and wedding):
        return
    db.add(EventLike(event_id=wedding.id, user_id=client.id))
    db.add(
        EventComment(
            event_id=wedding.id,
            user_id=client.id,
            body="Que mesa linda! Vocês montam a decoração de doces também?",
        )
    )
    db.flush()
    db.add(
        EventComment(
            event_id=wedding.id,
            user_id=owner.id,
            body="Obrigada, Marcos! Montamos sim, a mesa de doces é toda feita por nós.",
        )
    )


def _demo_gestao(db: Session) -> None:
    """Lançamentos de exemplo na aba Gestão, tirados da planilha de demonstração."""
    from app.routers.gestao import import_data  # evita import circular
    from app.schemas import FinanceImport

    if db.scalar(select(StockItem.id).limit(1)) is not None:
        return
    data = json.loads((DEMO_DIR / "gestao.json").read_text(encoding="utf-8"))
    import_data(db, FinanceImport.model_validate(data))

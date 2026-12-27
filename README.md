# Brunoise Gastronomia · site do buffet

Site completo para um buffet: apresentação da dona e da história da empresa, portfólio de
eventos com fotos, área do cliente e **pedido de orçamento que vira uma conversa** entre o
cliente e o buffet, tudo guardado no próprio site. A dona edita textos, fotos e portfólio por
um painel, sem mexer em código.

Feito com **FastAPI**, **SQLAlchemy 2** e **PostgreSQL**, com a interface em JavaScript puro
servida pela própria API.

> Marca, logo e cores da **Brunoise Gastronomia** (vinho e cobre da logo, sobre marfim). A
> chef "Helena Duarte", os textos de história e os eventos do portfólio de demonstração são
> exemplos, e as fotos são ilustrações. No site de verdade, tudo é trocado pelo painel.

![Página inicial](docs/inicio.png)

## O que o site faz

**Para os visitantes**
- **Apresentação**: capa com foto, seção *Sobre mim* (foto, biografia e mais fotos) e
  *Nossa história* (como a empresa foi fundada, com ano de fundação e foto).
- **Portfólio**: eventos com várias fotos, filtro por tipo (casamento, 15 anos, corporativo…),
  página de cada evento e visualização ampliada das fotos (setas do teclado funcionam).
- Botão **Agendar evento** sempre à vista: leva ao pedido de orçamento.
- **Corações e comentários** nos eventos do portfólio: qualquer visitante vê; quem entra na conta
  deixa um coração ou um comentário/feedback. A dona responde com o selo do buffet e pode apagar
  comentários. Publicamente aparecem só o primeiro nome e a inicial do sobrenome.
- Acabamento de site profissional: capa em tela cheia com zoom lento na foto, números do
  buffet que contam ao aparecer (anos de história, eventos, convidados), faixa animada com os
  tipos de evento, seção *Para cada ocasião* com a capa de cada tipo, galeria em mosaico e
  visualizador de fotos com miniaturas e gesto de arrastar no celular. As animações respeitam
  quem pede "menos movimento" no sistema.

**Para os clientes**
- **Esqueci minha senha** por e-mail (link de 30 minutos, uma vez só) ou, sem e-mail configurado,
  pelo WhatsApp do buffet. Em *Minha conta*: trocar a senha, baixar os dados e excluir a conta.
- **Cadastro** com nome, e-mail, telefone/WhatsApp e cidade. Quem clica em *Agendar evento*
  sem conta cria a conta e volta direto para o pedido.
- **Pedido de orçamento em três etapas** (o evento, detalhes, revisar): tipo de evento em
  cartões com ícone, data, convidados com botões de +/−, local, faixa de investimento e
  detalhes. O pedido abre uma **conversa** com o buffet, onde os dois lados trocam mensagens
  e **fotos** (botão de foto, colar ou arrastar; prévia com legenda antes de enviar).
- Na revisão do pedido, cada item tem *alterar*: abre uma aba só com aquele campo, sem
  voltar ao início.
- **Minha conta**: lista de pedidos com situação e aviso de mensagens novas.
- **Notificações no celular e no computador** (barra de notificações do sistema): o cliente
  ativa com um toque e recebe mensagens do buffet, umas divertidas, com trocadilhos puxando
  para uma festa, e outras tranquilas, convidando a ver as fotos e conhecer a história. São
  2 por dia, em horários sorteados entre 7h e 19h (horário de Brasília). Depois das 19h
  nada é enviado. Tocar na notificação abre a página certa do site.

**Para a dona do buffet (painel)**
- **Orçamentos**: caixa de entrada com busca e filtro por situação (novo, em conversa,
  proposta enviada, fechado, não fechado), conversa ao lado e **ficha do cliente** com
  e-mail, telefone (com atalho para o WhatsApp), cidade e data de cadastro.
- **Portfólio**: publicar, editar e excluir eventos; enviar várias fotos de uma vez
  (arrastando), reordenar e escolher a capa.
- **Textos e fotos do site**: capa, biografia, história, contato e todas as fotos.
- **Clientes**: todos os cadastrados, com contato e quantidade de pedidos.
- **Cardápio**: os pacotes de buffet (com foto e valores por pessoa), coquetéis, o que está
  incluso e os pratos à escolha aparecem na página inicial (menu "Cardápio"). A dona edita em
  Gestão › Cardápio (busca de pratos, valores, fotos e a opção de esconder os valores do site).
- **Gestão**: o que antes era a planilha de estoque, DRE e precificação, agora dentro do
  painel (computador e celular):
  - **Resumo**: receita, lucro e margem do ano, eventos, ticket por convidado, valor em
    estoque, preço sugerido, itens para repor e próximos eventos, com gráficos.
  - **DRE** gerencial mês a mês (regime de competência), com análise vertical e indicadores.
  - **Eventos** (receita, CMV, custos diretos e margem de cada um), **Estoque** (saldo, custo
    médio, situação e sugestão de compra), **Compras**, **Saídas** e **Despesas**.
  - **Precificação**: simulações com o cardápio por convidado, preço sugerido e o que falta
    comprar.
  - **Configurações**: alíquotas, listas e categorias de despesa (com a linha do DRE); importar
    a planilha antiga (.ods) e baixar tudo em .xlsx (cópia de segurança / contador).
  - Na conversa de um orçamento, "Criar evento na gestão" leva cliente, data e convidados.
  - Custo médio móvel: cada saída usa o custo médio do dia em que aconteceu.
- **Notificações**: quantos clientes ativaram, os horários sorteados de hoje e todas as
  mensagens que podem ser enviadas.

| Sobre mim | Portfólio |
|---|---|
| ![Sobre mim](docs/sobre.png) | ![Portfólio](docs/portfolio.png) |
| **Conversa do orçamento (cliente)** | **Painel: orçamentos e ficha do cliente** |
| ![Conversa](docs/conversa.png) | ![Painel](docs/painel.png) |
| **Painel: textos e fotos** | **No celular** |
| ![Painel do site](docs/painel-site.png) | ![Celular](docs/celular.png) |

## Detalhes técnicos

| Tema | Como aparece no código |
|---|---|
| API REST | FastAPI com validação Pydantic, erros em português campo a campo, OpenAPI em `/docs` |
| Banco | SQLAlchemy 2 (ORM tipado), SQLite no desenvolvimento e PostgreSQL em produção |
| Fotos | Guardadas no banco (sobrevivem a novos deploys). Toda foto é reaberta pelo Pillow: só entra imagem de verdade, o tamanho cai para no máximo 1920 px e os dados de GPS/EXIF do celular são removidos. Cache de um ano no navegador |
| Conversa | Mensagens novas por consulta a cada 4 s (`?after=`), sem WebSocket: funciona em qualquer hospedagem. Contagem de não lidas por id da última mensagem lida. Fotos da conversa são particulares: o endereço leva uma chave aleatória que só os participantes recebem |
| Barreira por IP | IPs de **VPN e datacenter** (lista X4BNet, ~55 mil faixas, atualizada todo dia) passam por uma **verificação de segurança** antes de abrir o site. **Fora do Brasil** (blocos oficiais da LACNIC) o site abre com limite baixo de acessos, e entrar, cadastrar, pedir orçamento, comentar ou mandar mensagens pede a verificação. Quem abusa depois de liberado (excesso de acessos, senhas erradas, respostas falsas) fica **24 h preso no desafio**, que nunca é aprovado. IPs do Brasil nunca são marcados, só desacelerados (429) numa enxurrada. Robôs do Google/Bing confirmados por DNS e prévias de link (WhatsApp etc.) continuam funcionando |
| IP real | Lido do cabeçalho que a Cloudflare do Render preenche (`CF-Connecting-IP`); o `X-Forwarded-For` pode ser forjado pelo visitante e não é usado |
| Segurança | Senhas com PBKDF2 + sal, JWT que deixa de valer ao trocar a senha, limite de tentativas de login e de troca de senha, cada cliente só vê os próprios pedidos (pedido alheio responde 404), cadastro nunca cria administrador. Limites contra spam: 5 contas por conexão por hora, 5 pedidos por cliente por dia, 30 mensagens a cada 10 min. Envios acima de 12 MB recusados antes de ler. Cabeçalhos: CSP sem script dentro da página, HSTS (produção), Permissions-Policy, COOP, nosniff, frame-ancestors. Bibliotecas de CDN conferidas por hash (SRI). No CI: `pip-audit` (bibliotecas com falhas conhecidas) e `bandit` (padrões perigosos); Dependabot avisa de versões novas |
| Desempenho | Texto (JS, CSS, JSON) vai comprimido com gzip; scripts e estilos são conferidos por ETag a cada visita e imagens ficam 1 dia no cache do navegador |
| Qualidade | 246 testes com pytest rodando no SQLite **e no PostgreSQL** a cada push (GitHub Actions), Ruff |
| Notificações | Web Push implementado no próprio projeto (RFC 8291 para cifrar, RFC 8292/VAPID para assinar), testado contra o exemplo oficial da RFC. Funciona no Chrome, Edge, Firefox e Safari (no iPhone, com o site adicionado à Tela de Início). A chave do site é gerada e guardada no banco. Só aceita endereços dos serviços de push conhecidos (Google, Mozilla, Apple, Microsoft) |
| Gestão | Contas em `app/finance.py`, rotas em `/admin/gestao/...` (só a administração). Chart.js (gráficos) e SheetJS (importar .ods / baixar .xlsx) são carregados só nessa aba; a planilha importada é lida no navegador |
| Hash das bibliotecas | Ao trocar a versão do SheetJS ou do Chart.js em `static/gestao.js`, gere o hash novo: `curl -s URL \| openssl dgst -sha384 -binary \| base64` e coloque como `sha384-...` |
| Entrega | Docker e Blueprint do Render (`render.yaml` com PostgreSQL; `render-demo.yaml` para demonstração) |

```
app/
├── main.py           # monta a aplicação, cabeçalhos de segurança, site em /
├── models.py         # tabelas: usuários, conteúdo, fotos, eventos, pedidos, mensagens
├── schemas.py        # validação de entrada e formato de saída
├── images.py         # tratamento das fotos enviadas (Pillow)
├── agenda.py         # envio do pedido fechado para a Agenda da equipe
├── recovery.py       # "Esqueci a senha" por e-mail
├── backup.py         # cópia de segurança do banco (computador e Dropbox)
├── routers/          # auth, site, portfolio, quotes, push, gestao
├── seed.py           # conta da administração e site de demonstração
└── static/           # interface (HTML, CSS e JavaScript puro)
```

## Rodar no computador

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
SEED_DEMO=true uvicorn app.main:app --reload       # http://127.0.0.1:8000
```

Com `SEED_DEMO=true`, a tela de entrada oferece as contas de exemplo:

| Conta | E-mail | Senha |
|---|---|---|
| Cliente | `marcos@cliente.dev` | `demo12345` |
| Administração | `helena@buffet.dev` | `demo12345` |

Testes: `pytest` (ou, contra PostgreSQL, `TEST_DATABASE_URL=postgresql://... pytest`).

## Ligação com a Agenda da equipe

Ao marcar um pedido como **Fechado**, o painel pede horários e quantidade de garçons, e o evento vai
sozinho para a Agenda, que avisa a equipe. Se ela estiver desligada, o pedido fecha assim mesmo e
fica com o envio pendente: use **Enviar para a Agenda** no pedido.

No mesmo computador, rode `bash conectar-site.sh` e depois `bash ligar-tudo.sh` na pasta da Agenda.
Só o site, na porta 8001: `bash iniciar.sh`. O arquivo `.env` guarda a senha da ligação: não o envie ao
GitHub.

O site confere a Agenda a cada 2 minutos. Evento cancelado ou excluído lá aparece no pedido como
**Evento cancelado na Agenda**, e as datas dos eventos lançados direto nela entram no aviso "já temos
evento nessa data" (o cliente só sabe que a data tem evento). Com a Agenda desligada, vale a última
conferência.

Quando um cliente exclui a conta, a Agenda também apaga nome, contato, endereço e observações dele. Se
ela estiver desligada, o site guarda só o código do pedido e tenta de novo sozinho.

O envio é de servidor para servidor (`app/agenda.py`), com `https` obrigatório fora do próprio
computador e sem seguir redirecionamentos. Cada pedido tem um código único: repetir não duplica.

## Cópia de segurança

O `iniciar.sh` faz uma cópia ao abrir e o sistema faz outra por dia enquanto está ligado. Ficam em
`backups` (as 14 mais novas) e no Dropbox, em `Backup Brunoise/site` (as 14 mais novas). Fotos
ficam dentro do banco, então vão junto. O `.env` nunca é copiado. A cópia tem dados pessoais:
proteja a conta do Dropbox com verificação em duas etapas e não compartilhe a pasta.

A pasta do Dropbox é procurada em `BACKUP_DIR` (no `.env`), depois em `~/.dropbox/info.json` e em
`~/Dropbox`. Se não for achada, aparece um aviso e o sistema abre mesmo assim. O aplicativo do
Dropbox precisa estar ligado para a cópia subir para a nuvem.

Para fazer uma cópia a qualquer hora:

```bash
.venv/bin/python scripts/backup.py
```

**Restaurar.** Encerre o sistema (Ctrl+C), escolha o arquivo pela data no nome e rode, na pasta do
projeto, trocando o nome do arquivo:

```bash
rm -f buffet.db-wal buffet.db-shm buffet.db-journal
cp "$HOME/Dropbox/Backup Brunoise/site/ARQUIVO.db" buffet.db
chmod 600 buffet.db
bash iniciar.sh
```

Em um computador novo, instale o Dropbox, espere a pasta sincronizar, crie o `.env` de novo (ele não
está na cópia) e siga os passos acima.

Vale para o banco SQLite deste computador. Com PostgreSQL (hospedagem), use o backup de lá.

Uma conta excluída pelo cliente continua nas cópias antigas até elas serem substituídas. Se restaurar
uma cópia de antes da exclusão, exclua a conta de novo.

## Esqueci a senha, por e-mail

Sem configurar nada, "Esqueci minha senha" abre o WhatsApp do buffet, e a dona cria uma senha
provisória em **Clientes**. Para o site mandar o link sozinho, preencha no `.env` (ou no painel da
hospedagem) e abra o site de novo:

```bash
PUBLIC_URL=https://seubuffet.com.br
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=seubuffet@gmail.com
SMTP_PASSWORD=a senha de app
```

No Gmail, a senha é uma *senha de app*: ative a verificação em duas etapas da conta Google e crie uma
em <https://myaccount.google.com/apppasswords>. A senha normal da conta não funciona aqui.

- `PUBLIC_URL` precisa abrir no celular do cliente. Com o site só neste computador
  (`http://127.0.0.1:8001`), o link do e-mail não abre para mais ninguém.
- O **plano gratuito do Render bloqueia as portas de e-mail** (25, 465 e 587): o e-mail só sai
  em um plano pago.
- Para testar, peça a troca na tela de entrar. Se não chegar, o registro do servidor diz o motivo
  (ex.: `SMTPAuthenticationError` é senha recusada).

O link vale 30 minutos e uma vez só, a senha nova desconecta todos os aparelhos, e a resposta na tela é
a mesma com ou sem conta (máximo de 3 pedidos por e-mail e 10 por conexão a cada hora).

## Publicar

### Site de verdade (dados permanentes)

1. No [Render](https://render.com): **New → Blueprint** e escolha este repositório (usa o
   `render.yaml`, que cria o site e um PostgreSQL).
2. Preencha `OWNER_EMAIL`, `OWNER_PASSWORD` (mínimo 8 caracteres) e `OWNER_NAME`: é o login
   da dona do buffet. A conta é criada ao iniciar o servidor.
3. Entre no site com esse e-mail e use o **Painel** para trocar textos, fotos e portfólio.

O PostgreSQL gratuito do Render expira em 30 dias; para um cliente real, use o plano pago
mais barato do banco (ou outro PostgreSQL, informando `DATABASE_URL`).

### Demonstração

Use o `render-demo.yaml` (**New → Blueprint**, apontando para esse arquivo). Ele sobe o site de
exemplo num SQLite interno, que volta ao exemplo sempre que o servidor reinicia.

### Variáveis de ambiente

| Variável | Para quê |
|---|---|
| `DATABASE_URL` | PostgreSQL (`postgres://...`). Sem ela, usa SQLite local |
| `SECRET_KEY` | Assina os logins. Obrigatória em produção |
| `OWNER_EMAIL`, `OWNER_PASSWORD`, `OWNER_NAME` | Conta da administração |
| `SEED_DEMO` | `true` preenche o site de exemplo (só com o banco vazio) |
| `MAX_UPLOAD_MB` | Tamanho máximo de cada foto enviada (padrão 10) |
| `PUSH_PER_DAY` | Notificações por dia para os clientes (padrão 2; `0` desliga) |
| `PUSH_START_HOUR`, `PUSH_END_HOUR` | Janela de envio, horário de Brasília (padrão 7 e 19) |
| `PUSH_SUBJECT` | Contato do site para os serviços de push (`mailto:...`) |
| `PUBLIC_URL` | Endereço público (`https://seudominio.com.br`) usado nas prévias de link (vazio usa o da requisição) e no link do e-mail de senha nova (aí é obrigatório) |
| `IPGUARD_ENABLED` | `false` desliga a barreira por IP (padrão: ligada) |
| `IPGUARD_COUNTRY_SOURCES`, `IPGUARD_VPN_SOURCES` | Outras fontes para as listas (URLs ou arquivos, separados por vírgula) |
| `CLIENT_IP_HEADERS` | De onde ler o IP real (padrão `cf-connecting-ip,true-client-ip`). Fora do Render, ajuste para o seu proxy |
| `AGENDA_URL` | Endereço da Agenda da equipe (`https://`). Só funciona com a Agenda na internet |
| `INTEGRATION_TOKEN` | Senha da ligação, 32 caracteres ou mais, igual à da Agenda |
| `AGENDA_PUBLIC_URL` | Endereço do link "Área da equipe" no rodapé (padrão: `AGENDA_URL`) |
| `VAPID_PRIVATE_KEY` | Opcional: chave das notificações. Sem ela, o site gera uma e guarda no banco |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM` | E-mail automático de "Esqueci a senha" (veja acima). Exige o `PUBLIC_URL` |
| `BACKUP_DIR` | Pasta do Dropbox para a cópia de segurança. Vazia: o sistema procura sozinho |
| `RETENTION_DECLINED_MONTHS` | Meses até apagar pedidos que não fecharam (padrão 12; 0 desliga) |
| `RETENTION_CLOSED_MONTHS` | Meses até apagar pedidos fechados (padrão 60; 0 desliga) |
| `RETENTION_IDLE_ACCOUNT_MONTHS` | Meses até apagar contas que nunca pediram orçamento nem comentaram (padrão 24; 0 desliga) |

**Privacidade (LGPD):** o cadastro exige o aceite dos Termos e da Política (data e versão ficam
gravadas; mude `TERMS_VERSION` em `app/legal.py` quando os textos mudarem), as novidades por
notificação são um consentimento à parte, e a conta tem "Baixar meus dados" e "Excluir minha conta".
Se mudar os prazos acima, atualize também o texto da seção "Por quanto tempo guardamos" em
`renderPrivacy` (`app/static/app.js`). Licenças de terceiros: `docs/LICENCAS.md`.

**Notificações e o plano gratuito do Render:** o servidor gratuito "dorme" depois de 15 minutos
sem visitas, e dormindo ele não envia nada (a notificação daquele horário é pulada, nunca
enviada fora da janela). Para enviar todo dia, use um plano pago ou um monitor que visite
`/health` a cada 10 minutos (ex.: UptimeRobot).

## Licença

MIT

## Leitura de cupom por foto (Gestão)

Botão "Ler cupom" na Gestão: a dona fotografa o cupom, o servidor lê o texto com o Tesseract (OCR em português, instalado no `Dockerfile`, sem serviço externo) e mostra uma tela de conferência para corrigir, remover e acrescentar itens. Só depois de "Confirmar compra" as compras entram no estoque. A foto não é guardada. Sem o Tesseract (ambiente local), o botão avisa que a leitura não está disponível. A leitura erra com foto escura ou torta, por isso a conferência é obrigatória.

## Melhorias de experiência (auditoria de dezembro/2026)

- **Respostas prontas** (só a dona vê): edite em Textos e fotos do site; aparecem como botões na conversa (`/admin/quick-replies`).
- **Aviso de data ocupada** no pedido de orçamento: só diz "sim" ou "não" (evento confirmado/realizado ou pedido fechado na data), sem expor dados (`GET /quotes/data-ocupada`).
- **Desistir do pedido** (cliente) e **imprimir/salvar em PDF** o resumo do pedido e da conversa (impressão do navegador, sem biblioteca).
- **Lembrete automático**: proposta enviada sem resposta há `REMINDER_DAYS` dias (padrão 3, 0 desliga) gera um lembrete por notificação, uma vez por pedido. Só roda com `PUSH_SCHEDULER=true`.

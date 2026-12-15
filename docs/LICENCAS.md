# Licenças de terceiros

Conferido em 15/12/2026. Resumo do que o site usa e o que cada licença exige.

## Código (Python, instalado por `requirements.txt`)

| Pacote | Licença | Observação |
|---|---|---|
| fastapi, SQLAlchemy, pydantic, PyJWT | MIT | Manter o aviso de licença (já vem nos pacotes). |
| uvicorn | BSD-3-Clause | Idem. |
| cryptography | Apache-2.0 ou BSD-3-Clause | Idem. |
| python-multipart, tzdata | Apache-2.0 | Idem. |
| Pillow | MIT-CMU | Idem. |
| psycopg | LGPL-3.0 | Usado sem modificação, como biblioteca instalada. Não copie nem altere o código dele dentro do projeto. |

Nenhuma dessas licenças exige abrir o código do site. O site em si é MIT (`LICENSE`).

## Código no navegador

| Item | Licença | Onde |
|---|---|---|
| Chart.js 4.4.1 | MIT | `app/static/vendor/` (com a licença ao lado) |
| SheetJS (planilhas .xlsx) | Apache-2.0 | Carregado do `cdn.sheetjs.com` só na Gestão (área da dona), com verificação de integridade (SRI) |

## Fontes de letra

| Fonte | Licença | Onde |
|---|---|---|
| Fraunces | SIL OFL 1.1 | `app/static/fonts/` (texto da licença junto) |
| DM Sans | SIL OFL 1.1 | `app/static/fonts/` (texto da licença junto) |

A OFL permite uso comercial e hospedagem própria; não pode vender as fontes isoladamente.
Desde 15/12/2026 as fontes são servidas pelo próprio site (antes vinham do Google, o que
enviava o IP do visitante a terceiros).

## Imagens: PRECISA DE CONFIRMAÇÃO DO DONO DO SITE

O código não registra de onde veio cada foto. Antes de publicar a versão final, confirme:

- `app/static/cardapio/*`: fotos dos pratos. Confirmar que são da Brunoise (ou que a Brunoise
  tem autorização de quem fotografou).
- `app/demo/*`: fotos usadas só na demonstração (`SEED_DEMO=true`). Confirmar a origem e a
  licença de cada uma. **Não vão para a versão real**: a Gracielle envia as próprias fotos
  pelo painel. O retrato da chef e os depoimentos da demonstração são exemplos e não podem
  aparecer como se fossem reais.
- Fotos enviadas por clientes no chat: ficam só na conversa do pedido e não são usadas no site.
- Fotos de pessoas (clientes, convidados) em eventos do portfólio: guardar autorização de uso
  de imagem.

## Logos e marcas de clientes

O site não exibe logos de clientes. Só use um logo com autorização por escrito da empresa.

# Scraper Hub

Coleta automática de 4 temas para devs e renderização em uma página estática. O pipeline roda a cada 12 horas no GitHub Actions, grava os resultados em JSON e o `index.html` lê esses arquivos.

**Temas coletados**

| Tema | Fonte | Arquivo gerado |
|---|---|---|
| Projetos JS | GitHub Search API | `output/javascript_report.json` |
| Projetos Python | GitHub Search API | `output/python_report.json` |
| Developer News | Feeds RSS/Atom de sites selecionados + Hacker News filtrado | `output/news_report.json` |
| Developer Resources | Lista curada de sites oficiais, acadêmicos e cursos gratuitos + repositórios escolhidos | `output/resources_report.json` |

Site publicado: https://liberstack.github.io/scraper-hub/

## Estrutura

```
scraper-hub/
├── .github/
│   └── workflows/
│       └── pipeline.yml        # roda a cada 12h e commita output/
├── output/                     # relatórios JSON gerados
├── scripts/
│   ├── config.json             # limites, queries e timeouts
│   ├── export.py               # helpers compartilhados (config, HTTP, gravação)
│   ├── main.py                 # orquestra os 4 scrapers
│   ├── requirements.txt
│   ├── scraper_javascript.py
│   ├── scraper_news.py
│   ├── scraper_python.py
│   └── scraper_resources.py
├── .gitignore
└── index.html                  # renderiza os JSONs (CSS inline)
```

## Como funciona

1. O workflow `Pipeline` dispara a cada 12 horas (00:00 e 12:00 UTC) ou manualmente.
2. `scripts/main.py` roda os 4 scrapers em sequência.
3. Cada scraper grava seu JSON em `output/`.
4. O workflow commita `output/` de volta no repositório, só se algo mudou.
5. O `index.html` faz `fetch` dos 4 JSONs e mostra tudo em abas, com filtro de texto.

Se um scraper falhar, os outros continuam e o JSON antigo dele é mantido. Um relatório vazio nunca sobrescreve um existente.

## Rodar localmente

Requer Python 3.10+.

```bash
pip install -r scripts/requirements.txt
python scripts/main.py
```

Para ver o `index.html`, use um servidor local (o `fetch` não funciona abrindo o arquivo direto):

```bash
python -m http.server
```

Depois abra http://localhost:8000.

### Token do GitHub (opcional)

Sem token, a GitHub Search API limita a 10 buscas por minuto e a API de repositórios a 60 requisições por hora. Para rodar local com limite maior:

```bash
export GITHUB_TOKEN=seu_token
python scripts/main.py
```

No Actions isso já é automático (`secrets.GITHUB_TOKEN`).

## Configuração

Tudo fica em `scripts/config.json`:

| Chave | O que controla |
|---|---|
| `javascript` / `python` | janela em dias, mínimo de estrelas e quantidade de itens |
| `news` | lista de `feeds`, idade máxima das notícias, itens por feed e filtro do Hacker News |
| `resources` | categorias, lista de `sites` e lista de `repos` curados |
| `github.delay_seconds` | pausa entre buscas, para respeitar o rate limit |
| `timeout` | timeout das requisições, em segundos |

### Curadoria do Developer News

O News não aceita qualquer link. Só entram posts dos sites listados em `news.feeds` (RSS/Atom) e links do front page do Hacker News cujo domínio esteja em `news.hackernews.allowed_domains` e que tenham pelo menos `min_points` pontos.

- **Adicionar um site**: inclua `{ "name": "Nome", "url": "https://site.com/feed" }` em `news.feeds`.
- **Remover um site**: apague a linha dele.
- **Desligar o Hacker News**: `"enabled": false`.

Se um feed falhar (bloqueio, URL mudou), os outros continuam e o erro aparece no log do Actions e no campo `errors` do `news_report.json`.

### Curadoria do Developer Resources

O Resources não faz busca por ranking. Só entra o que está listado em `resources.sites` e `resources.repos`, agrupado em três categorias: documentação oficial, acadêmico e cursos e livros gratuitos.

- **Adicionar um site**: inclua `{ "name": "Nome", "url": "https://site.com", "category": "docs", "provider": "Quem mantém", "description": "Uma linha" }` em `resources.sites`. A `category` é uma das chaves de `resources.categories`.
- **Adicionar um repositório**: inclua `{ "repo": "dono/nome", "category": "courses", "description": "Uma linha" }` em `resources.repos`. Estrelas e data de atualização vêm da API.
- **Remover**: apague a entrada.

A cada run o scraper abre cada site para ver se está no ar. Quem não responde continua na lista, marcado como "não respondeu na última checagem", e o aviso vai para o campo `errors` do `resources_report.json`. Sites que só bloqueiam robô (403/429) contam como no ar.

## Deploy

1. **Settings → Actions → General → Workflow permissions**: marque **Read and write permissions**.
2. **Settings → Pages**: branch `main`, pasta `/ (root)`.
3. **Actions → Pipeline → Run workflow** para gerar os dados pela primeira vez.
4. Rode `git pull` para trazer o commit do bot.

Para mudar a frequência, edite o `cron` em `.github/workflows/pipeline.yml`.

## Problemas comuns

- **Push do bot dá erro 403**: faltou a permissão *Read and write* (passo 1 do deploy).
- **Aba sem dados**: o scraper daquele tema falhou; veja o log do job no Actions.
- **Conflito em `output/` ao dar push**: o bot commitou antes. Use `git pull --rebase` e tente de novo.
- **Página mostra erro de carregamento**: você abriu o `index.html` direto no navegador; use `python -m http.server` ou o link do Pages.
- **Workflow parou de rodar**: o GitHub desativa agendamentos em repositórios sem atividade por 60 dias. Reative em Actions.
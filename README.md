# DevNews

Scraper de notícias para devs: feeds RSS/Atom escolhidos a dedo e Hacker News filtrado. Roda a cada 12h no GitHub Actions.

Site: https://liberstack.github.io/scraper-hub/

## Uso

    pip install -r scripts/requirements.txt
    python scripts/main.py
    python -m http.server

Gera `output/news_report.json` e `output/news_report.md`.

## Filtros (`scripts/config.json`)

- `feeds`: fontes aceitas.
- `block_title`: regex de títulos descartados.
- `max_age_days`, `max_per_feed`, `limit`: volume.
- `hackernews`: domínios permitidos e pontuação mínima.

Cada link é aberto na coleta; 404, erro de servidor, timeout e redirecionamento para a home são descartados. 401/403/429 ficam, pois costumam ser bloqueio a robô.

- `stackoverflow`: perguntas em alta via API oficial.
- `min_items`: abaixo disso o Actions mostra um aviso.

O relatório traz `trends`: os termos mais repetidos nos títulos.

## Testes

    python -m unittest discover -s scripts

"""Recursos gratuitos para devs, só de fontes curadas à mão.

Nada entra por ranking de estrelas. Tudo vem de duas listas em config.json:

- resources.sites: documentação oficial, sites acadêmicos e cursos gratuitos.
  O scraper abre cada site para checar se está no ar e, se a entrada não tiver
  descrição, lê a meta description da página.
- resources.repos: repositórios do GitHub escolhidos por nome (owner/repo).
  O scraper busca estrelas e data da última atualização pela API.

As categorias (docs, academic, courses) e seus nomes ficam em resources.categories.
Para adicionar ou remover uma fonte, edite o config.json (não precisa mexer aqui).
"""
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser

import requests

import export

OUTPUT_FILE = "resources_report.json"
MAX_BYTES = 200_000  # basta o começo da página para achar a meta description
# o site respondeu, só barrou o robô: conta como no ar
BOT_BLOCKED = (401, 403, 429)


class MetaParser(HTMLParser):
    """Lê a meta description (ou og:description) de uma página."""

    def __init__(self):
        super().__init__()
        self.description = ""

    def handle_starttag(self, tag, attrs):
        if tag != "meta" or self.description:
            return
        attrs = dict(attrs)
        key = (attrs.get("name") or attrs.get("property") or "").lower()
        if key in ("description", "og:description"):
            self.description = " ".join((attrs.get("content") or "").split())


def check_site(site, config):
    """Abre o site uma vez. Devolve (no_ar, descrição lida da página)."""
    headers = {
        "User-Agent": config["user_agent"],
        "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8",
    }
    try:
        response = requests.get(
            site["url"], headers=headers, timeout=config["timeout"], stream=True
        )
    except requests.RequestException:
        return False, ""

    with response:
        status = response.status_code
        if status >= 400:
            return status in BOT_BLOCKED, ""
        if site.get("description"):
            return True, ""
        try:
            body = response.raw.read(MAX_BYTES, decode_content=True)
        except Exception:  # leitura quebrada não derruba a checagem
            return True, ""
        parser = MetaParser()
        parser.feed(body.decode(response.encoding or "utf-8", errors="ignore"))
        return True, parser.description


def site_item(site, online, scraped, label):
    return {
        "name": site["name"],
        "url": site["url"],
        "description": site.get("description") or scraped,
        "category": label,
        "provider": site.get("provider") or "",
        "source": "Site",
        "stars": None,
        "online": online,
        "updated_at": None,
    }


def repo_entry(entry, config, label):
    data = export.fetch_json(
        f"https://api.github.com/repos/{entry['repo']}",
        config,
        headers=export.github_headers(config),
    )
    time.sleep(config["github"]["delay_seconds"])
    repo = export.repo_item(data)
    return {
        "name": repo["name"],
        "url": repo["url"],
        "description": entry.get("description") or repo["description"],
        "category": label,
        "provider": entry["repo"].split("/")[0],
        "source": "GitHub",
        "stars": repo["stars"],
        "online": True,
        "updated_at": repo["updated_at"],
    }


def run(config):
    cfg = config["resources"]
    labels = cfg["categories"]
    order = list(labels)
    entries = []  # (id da categoria, item)
    errors = []

    sites = cfg["sites"]
    with ThreadPoolExecutor(max_workers=cfg.get("workers", 8)) as pool:
        results = list(pool.map(lambda s: check_site(s, config), sites))

    for site, (online, scraped) in zip(sites, results):
        if not online:
            errors.append(f"{site['name']}: não respondeu")
            print(f"[aviso] {site['name']}: não respondeu", file=sys.stderr)
        label = labels.get(site["category"], site["category"])
        entries.append((site["category"], site_item(site, online, scraped, label)))

    for entry in cfg["repos"]:
        try:
            label = labels.get(entry["category"], entry["category"])
            entries.append((entry["category"], repo_entry(entry, config, label)))
        except RuntimeError as exc:
            errors.append(f"{entry['repo']}: {exc}")
            print(f"[aviso] {entry['repo']}: {exc}", file=sys.stderr)

    # sem nenhuma fonte respondendo (ex.: sem rede) não vale sobrescrever o relatório bom
    if not any(item["online"] for _, item in entries):
        raise RuntimeError("nenhuma fonte respondeu; relatório anterior mantido")

    # agrupa por categoria, na ordem do config; dentro dela vale a ordem em que você listou
    entries.sort(key=lambda e: order.index(e[0]) if e[0] in order else len(order))
    items = [item for _, item in entries]

    return export.save_report(
        OUTPUT_FILE,
        "Fontes curadas: documentação oficial, acadêmico e cursos gratuitos",
        items,
        {"errors": errors} if errors else None,
    )
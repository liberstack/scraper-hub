"""Notícias para devs: feeds RSS/Atom de sites selecionados + Hacker News filtrado.

Em vez de aceitar qualquer link, só entram:
- posts dos feeds listados em config.json -> news.feeds
- links do front page do Hacker News cujo domínio está em
  news.hackernews.allowed_domains e que passam de news.hackernews.min_points

Para adicionar ou remover uma fonte, edite o config.json (não precisa mexer aqui).
"""
import html
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urlparse

import requests

import export

OUTPUT_FILE = "news_report.json"
HN_URL = "https://hn.algolia.com/api/v1/search"
SO_URL = "https://api.stackexchange.com/2.3/questions"
DATE_FORMAT = "%Y-%m-%dT%H:%M:%SZ"


# ---------------------------------------------------------------- HTTP

def fetch_text(url, config, retries=2):
    """Baixa o conteúdo bruto (bytes) de um feed, com retry simples."""
    headers = {
        "User-Agent": config["user_agent"],
        "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml, */*",
    }
    last_error = None
    for attempt in range(1, retries + 1):
        try:
            response = requests.get(url, headers=headers, timeout=config["timeout"])
            response.raise_for_status()
            return response.content
        except requests.RequestException as exc:
            last_error = exc
            if attempt < retries:
                time.sleep(2 * attempt)
    raise RuntimeError(f"falha ao buscar {url}: {last_error}")


# ---------------------------------------------------------------- parsing RSS/Atom

def local_name(tag):
    """Nome da tag sem namespace ({ns}title -> title)."""
    return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else ""


def child_text(node, name):
    for child in node:
        if local_name(child.tag) == name and child.text and child.text.strip():
            return child.text.strip()
    return None


def parse_date(value):
    """Aceita data ISO 8601 (Atom) ou RFC 822 (RSS). Devolve datetime UTC ou None."""
    if not value:
        return None
    value = value.strip()
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        try:
            dt = parsedate_to_datetime(value)
        except (TypeError, ValueError):
            return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def entry_date(entry):
    for name in ("published", "pubDate", "date", "updated"):
        parsed = parse_date(child_text(entry, name))
        if parsed:
            return parsed
    return None


def entry_link(entry):
    fallback = None
    for child in entry:
        if local_name(child.tag) != "link":
            continue
        href = child.get("href")
        if href:  # Atom
            if child.get("rel", "alternate") == "alternate":
                return href.strip()
            fallback = fallback or href.strip()
        elif child.text and child.text.strip():  # RSS
            return child.text.strip()
    return fallback


def entry_author(entry):
    for child in entry:
        name = local_name(child.tag)
        if name == "creator" and child.text and child.text.strip():
            return child.text.strip()
        if name == "author":
            nested = child_text(child, "name")
            if nested:
                return nested
            if child.text and child.text.strip():
                return child.text.strip()
    return None


def entry_tags(entry):
    tags = []
    for child in entry:
        if local_name(child.tag) == "category":
            tag = child.get("term") or (child.text or "").strip()
            if tag and tag not in tags:
                tags.append(tag)
    return tags[:4]


def is_http_url(url):
    if not url:
        return False
    parsed = urlparse(url)
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def parse_feed(content, source):
    """Converte um feed RSS 2.0, RSS 1.0 ou Atom na lista de itens do relatório."""
    root = ET.fromstring(content)
    items = []
    for node in root.iter():
        if local_name(node.tag) not in ("item", "entry"):
            continue
        title = " ".join((child_text(node, "title") or "").split())
        link = entry_link(node)
        published = entry_date(node)
        # sem título, link válido ou data não dá para filtrar nem exibir: descarta
        if not title or not is_http_url(link) or not published:
            continue
        items.append(
            {
                "title": title,
                "url": link,
                "discussion_url": None,
                "source": source,
                "score": None,
                "comments": None,
                "author": entry_author(node),
                "published_at": published.strftime(DATE_FORMAT),
                "tags": entry_tags(node),
            }
        )
    return items


# ---------------------------------------------------------------- fontes

def collect_feeds(config):
    cfg = config["news"]
    cutoff = (datetime.now(timezone.utc) - timedelta(days=cfg["max_age_days"])).strftime(DATE_FORMAT)
    items = []
    errors = []

    for feed in cfg["feeds"]:
        try:
            parsed = parse_feed(fetch_text(feed["url"], config), feed["name"])
        except (RuntimeError, ET.ParseError) as exc:
            errors.append({"source": feed["name"], "url": feed["url"], "error": str(exc)})
            print(f"[aviso] feed {feed['name']}: {exc}", file=sys.stderr)
            continue

        recent = [i for i in parsed if i["published_at"] >= cutoff
                  and not is_junk(i["title"], cfg["block_title"])]
        recent.sort(key=lambda i: i["published_at"], reverse=True)
        items.extend(recent[: cfg["max_per_feed"]])

    return items, errors


def fetch_hackernews(config):
    """Front page do HN, mas só links de domínios permitidos e com pontuação mínima."""
    cfg = config["news"]["hackernews"]
    allowed = [d.lower() for d in cfg["allowed_domains"]]
    data = export.fetch_json(
        HN_URL, config, params={"tags": "front_page", "hitsPerPage": 50}
    )

    items = []
    for hit in data.get("hits", []):
        title = hit.get("title")
        url = hit.get("url")
        if not title or not is_http_url(url):
            continue
        if (hit.get("points") or 0) < cfg["min_points"]:
            continue
        host = (urlparse(url).hostname or "").lower()
        if not any(host == d or host.endswith("." + d) for d in allowed):
            continue
        items.append(
            {
                "title": title,
                "url": url,
                "discussion_url": f"https://news.ycombinator.com/item?id={hit.get('objectID')}",
                "source": "Hacker News",
                "score": hit.get("points") or 0,
                "comments": hit.get("num_comments") or 0,
                "author": hit.get("author"),
                "published_at": hit.get("created_at"),
                "tags": [host.removeprefix("www.")],
            }
        )
    return items


def fetch_stackoverflow(config):
    """Perguntas em alta no Stack Overflow, pela API oficial."""
    data = export.fetch_json(SO_URL, config, params={
        "site": "stackoverflow", "sort": "hot", "order": "desc",
        "pagesize": config["news"]["stackoverflow"]["limit"]})
    return [{
        "title": html.unescape(q["title"]),
        "url": q["link"],
        "discussion_url": None,
        "source": "Stack Overflow (perguntas)",
        "score": q.get("score"),
        "comments": q.get("answer_count"),
        "author": None,
        "published_at": datetime.fromtimestamp(q["creation_date"], timezone.utc).strftime(DATE_FORMAT),
        "tags": q.get("tags", [])[:4],
    } for q in data.get("items", [])]


# ---------------------------------------------------------------- qualidade

def is_junk(title, patterns):
    return any(re.search(p, title, re.IGNORECASE) for p in patterns)


def clean_url(url):
    """Remove parâmetros de rastreio (utm_*) e âncora."""
    p = urlparse(url)
    query = "&".join(q for q in p.query.split("&") if q and not q.startswith("utm_"))
    return p._replace(query=query, fragment="").geturl()


def check_link(item, config):
    """Devolve o item com a URL final, ou None se o link estiver quebrado."""
    try:
        with requests.get(item["url"], headers={"User-Agent": config["user_agent"]},
                          timeout=config["timeout"], stream=True) as r:
            # 401/403/429: o site só barrou o robô, no navegador abre
            if r.status_code >= 400 and r.status_code not in (401, 403, 429):
                return None
            # artigo que redireciona para a home é artigo removido
            if urlparse(item["url"]).path.strip("/") and not urlparse(r.url).path.strip("/"):
                return None
            if r.ok:
                item["url"] = clean_url(r.url)
    except requests.RequestException:
        return None
    return item


def dedupe(items):
    """Tira repetidas por URL ou título; a versão com pontuação do HN ganha."""
    seen, unique = set(), []
    for item in sorted(items, key=lambda i: i["score"] is None):
        keys = {clean_url(item["url"]).rstrip("/"), re.sub(r"\W+", "", item["title"].lower())}
        if not keys & seen:
            unique.append(item)
        seen |= keys
    return sorted(unique, key=lambda i: i.get("published_at") or "", reverse=True)


# ---------------------------------------------------------------- entrada

def run(config):
    """Coleta, filtra e valida. Devolve (itens, erros)."""
    cfg = config["news"]
    items, errors = collect_feeds(config)

    if cfg["hackernews"]["enabled"]:
        try:
            items.extend(fetch_hackernews(config))
        except RuntimeError as exc:
            errors.append({"source": "Hacker News", "url": HN_URL, "error": str(exc)})

    if cfg["stackoverflow"]["enabled"]:
        try:
            items.extend(fetch_stackoverflow(config))
        except RuntimeError as exc:
            errors.append({"source": "Stack Overflow", "url": SO_URL, "error": str(exc)})

    items = dedupe([i for i in items if not is_junk(i["title"], cfg["block_title"])])
    with ThreadPoolExecutor(max_workers=16) as pool:
        checked = list(pool.map(lambda i: check_link(i, config), items))
    good = dedupe([i for i in checked if i])
    print(f"{len(items) - len(good)} links descartados")
    return good[: cfg["limit"]], errors

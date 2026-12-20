"""Utilitários compartilhados pelos scrapers.

- carrega o config.json
- faz requisições HTTP com retry
- busca repositórios na GitHub Search API
- grava os relatórios JSON em output/
"""
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

SCRIPTS_DIR = Path(__file__).resolve().parent
ROOT = SCRIPTS_DIR.parent
OUTPUT = ROOT / "output"
CONFIG_PATH = SCRIPTS_DIR / "config.json"


def load_config():
    with open(CONFIG_PATH, encoding="utf-8") as f:
        return json.load(f)


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def fetch_json(url, config, params=None, headers=None, retries=3):
    """GET com retry e backoff simples. Devolve o JSON já convertido."""
    final_headers = {
        "User-Agent": config["user_agent"],
        "Accept": "application/json",
    }
    if headers:
        final_headers.update(headers)

    last_error = None
    for attempt in range(1, retries + 1):
        try:
            response = requests.get(
                url,
                params=params,
                headers=final_headers,
                timeout=config["timeout"],
            )
            response.raise_for_status()
            return response.json()
        except (requests.RequestException, ValueError) as exc:
            last_error = exc
            if attempt < retries:
                time.sleep(2 * attempt)
    raise RuntimeError(f"falha ao buscar {url}: {last_error}")


def github_headers(config):
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    token = os.environ.get(config["github"]["token_env"])
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def repo_item(repo):
    """Reduz o objeto de repositório da API ao que o index.html usa."""
    return {
        "name": repo.get("full_name"),
        "url": repo.get("html_url"),
        "description": repo.get("description") or "",
        "stars": repo.get("stargazers_count", 0),
        "forks": repo.get("forks_count", 0),
        "language": repo.get("language"),
        "topics": (repo.get("topics") or [])[:5],
        "created_at": repo.get("created_at"),
        "updated_at": repo.get("pushed_at"),
    }


def search_repos(config, query, limit):
    """Busca repositórios ordenados por estrelas (GitHub Search API)."""
    data = fetch_json(
        "https://api.github.com/search/repositories",
        config,
        params={
            "q": query,
            "sort": "stars",
            "order": "desc",
            "per_page": min(limit, 100),
        },
        headers=github_headers(config),
    )
    time.sleep(config["github"]["delay_seconds"])
    return [repo_item(r) for r in data.get("items", [])][:limit]


def save_report(filename, source, items, extra=None):
    """Grava output/<filename>. Recusa relatório vazio para não apagar dados bons."""
    if not items:
        raise RuntimeError("nenhum item retornado; relatório anterior mantido")

    payload = {
        "generated_at": now_iso(),
        "source": source,
        "count": len(items),
    }
    if extra:
        payload.update(extra)
    payload["items"] = items

    OUTPUT.mkdir(parents=True, exist_ok=True)
    target = OUTPUT / filename
    tmp = target.with_suffix(".json.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
        f.write("\n")
    tmp.replace(target)
    return payload

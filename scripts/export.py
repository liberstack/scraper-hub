"""Utilitários compartilhados pelos scrapers.

- carrega o config.json
- faz requisições HTTP com retry
- grava os relatórios JSON em output/
"""
import json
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

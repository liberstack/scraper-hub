"""Projetos Python novos e populares no GitHub."""
from datetime import datetime, timedelta, timezone

import export

OUTPUT_FILE = "python_report.json"


def run(config):
    cfg = config["python"]
    since = (datetime.now(timezone.utc) - timedelta(days=cfg["days"])).strftime("%Y-%m-%d")
    query = f"language:python created:>={since} stars:>={cfg['min_stars']}"
    items = export.search_repos(config, query, cfg["limit"])
    return export.save_report(
        OUTPUT_FILE,
        "GitHub Search API",
        items,
        {"query": query},
    )

"""Recursos gratuitos para devs: listas, roadmaps, cheatsheets e livros no GitHub."""
import export

OUTPUT_FILE = "resources_report.json"


def run(config):
    cfg = config["resources"]
    seen = {}
    errors = []

    for query in cfg["queries"]:
        try:
            for item in export.search_repos(config, query, cfg["per_query"]):
                seen.setdefault(item["name"], item)
        except RuntimeError as exc:
            errors.append(str(exc))

    if not seen and errors:
        raise RuntimeError(errors[0])

    items = sorted(seen.values(), key=lambda i: i["stars"], reverse=True)[: cfg["limit"]]
    return export.save_report(
        OUTPUT_FILE,
        "GitHub Search API",
        items,
        {"queries": cfg["queries"]},
    )

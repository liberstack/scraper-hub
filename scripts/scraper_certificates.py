"""Certificados e cursos gratuitos para devs: listas curadas no GitHub.

Só entram repositórios que batem com as queries de config.json -> certificates.queries
(já com piso de estrelas embutido na própria query). Para trocar o foco da aba,
edite as queries no config.json; não precisa mexer aqui.
"""
import export

OUTPUT_FILE = "certificates_report.json"


def run(config):
    cfg = config["certificates"]
    seen = {}
    errors = []

    for query in cfg["queries"]:
        try:
            for item in export.search_repos(config, query, cfg["per_query"]):
                seen.setdefault(item["name"], item)
        except RuntimeError as exc:
            errors.append(f"{query}: {exc}")

    if not seen:
        raise RuntimeError(errors[0] if errors else "nenhum item retornado")

    items = sorted(seen.values(), key=lambda i: i["stars"], reverse=True)[: cfg["limit"]]
    extra = {"queries": cfg["queries"]}
    if errors:
        extra["errors"] = errors
    return export.save_report(
        OUTPUT_FILE,
        "GitHub Search API",
        items,
        extra,
    )
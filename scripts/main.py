"""Orquestra os 5 scrapers e grava os relatórios em output/.

Uso (da raiz do projeto):
    python scripts/main.py

Se um scraper falhar, os outros continuam e o relatório antigo dele é mantido.
"""
import sys

import export
import scraper_certificates
import scraper_javascript
import scraper_news
import scraper_python
import scraper_resources

SCRAPERS = [
    ("javascript", scraper_javascript),
    ("python", scraper_python),
    ("news", scraper_news),
    ("resources", scraper_resources),
    ("certificates", scraper_certificates),
]


def main():
    config = export.load_config()
    ok = 0

    for name, module in SCRAPERS:
        try:
            payload = module.run(config)
            print(f"[ok] {name}: {payload['count']} itens")
            ok += 1
        except Exception as exc:  # um scraper quebrado não derruba os outros
            print(f"[erro] {name}: {exc}", file=sys.stderr)
            print(f"::warning::scraper {name} falhou: {exc}")

    print(f"{ok}/{len(SCRAPERS)} scrapers concluídos")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
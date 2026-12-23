"""Coleta as notícias e exporta JSON + Markdown em output/.

Uso (da raiz): python scripts/main.py
"""
import sys

import export
import scraper_news

SOURCE = "Feeds RSS/Atom selecionados + Hacker News (filtrado)"


def esc(text):
    return text.replace("\\", "\\\\").replace("[", "\\[").replace("]", "\\]").replace("<", "&lt;")


def to_markdown(report):
    lines = ["# DevNews", "", f"Atualizado em {report['generated_at']} (UTC) · {report['count']} notícias"]
    day = None
    for item in report["items"]:
        date = item["published_at"][:10]
        if date != day:
            day = date
            lines += ["", f"## {'/'.join(reversed(date.split('-')))}", ""]
        lines.append(f"- [{esc(item['title'])}](<{item['url']}>) ({item['source']})")
    if report.get("errors"):
        lines += ["", "---", "", "Fontes que falharam:", ""]
        lines += [f"- {e['source']}: <{e['url']}>" for e in report["errors"]]
    return "\n".join(lines) + "\n"


def export_reports(items, errors):
    report = export.save_report("news_report.json", SOURCE, items, {"errors": errors})
    (export.OUTPUT / "news_report.md").write_text(to_markdown(report), encoding="utf-8")
    return report


def main():
    try:
        report = export_reports(*scraper_news.run(export.load_config()))
    except Exception as exc:
        print(f"::error::scraper falhou: {exc}", file=sys.stderr)
        return 1
    print(f"[ok] {report['count']} notícias em output/")
    return 0


if __name__ == "__main__":
    sys.exit(main())

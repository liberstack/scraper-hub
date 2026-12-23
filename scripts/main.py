"""Coleta as notícias e exporta JSON + Markdown em output/.

Uso (da raiz): python scripts/main.py
"""
import re
import sys
from collections import Counter

import export
import scraper_news

SOURCE = "Feeds RSS/Atom selecionados + Hacker News (filtrado)"


def esc(text):
    return text.replace("\\", "\\\\").replace("[", "\\[").replace("]", "\\]").replace("<", "&lt;")


STOPWORDS = set("""the and for with from your you how why what when who are was were has have had not but
can will its it's this that these those into over about after before more most new now out our their them they
it he she than then all any one two first way using use used get gets make makes says said just like does don't should
could would python's is in on of to a an as at by be or we i my do if no so up via vs here his her been being
introducing announcing update updates released release today week year part available better""".split())


def trends(items, top=15):
    """Termos que aparecem em mais títulos (cada notícia conta uma vez)."""
    count = Counter()
    for item in items:
        words = re.findall(r"[a-z][a-z0-9.+#'-]*[a-z0-9+#]", item["title"].lower())
        count.update(set(words) - STOPWORDS)
    return [{"term": t, "count": n} for t, n in count.most_common(top) if n >= 3]


def to_markdown(report):
    lines = ["# DevNews", "", f"Atualizado em {report['generated_at']} (UTC) · {report['count']} notícias"]
    if report.get("trends"):
        lines += ["", "## Tendências", ""]
        lines += [f"- {t['term']}: {t['count']} notícias" for t in report["trends"]]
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
    report = export.save_report("news_report.json", SOURCE, items, {"errors": errors, "trends": trends(items)})
    (export.OUTPUT / "news_report.md").write_text(to_markdown(report), encoding="utf-8")
    return report


def main():
    try:
        config = export.load_config()
        report = export_reports(*scraper_news.run(config))
        minimum = config["news"]["min_items"]
        if report["count"] < minimum:
            print(f"::warning::só {report['count']} notícias (meta: {minimum}); veja 'errors' no JSON")
    except Exception as exc:
        print(f"::error::scraper falhou: {exc}", file=sys.stderr)
        return 1
    print(f"[ok] {report['count']} notícias em output/")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Notícias para devs: front page do Hacker News + top artigos do DEV."""
import export

OUTPUT_FILE = "news_reports.json"
HN_URL = "https://hn.algolia.com/api/v1/search"
DEVTO_URL = "https://dev.to/api/articles"


def fetch_hackernews(config):
    limit = config["news"]["hackernews_limit"]
    data = export.fetch_json(
        HN_URL, config, params={"tags": "front_page", "hitsPerPage": limit}
    )
    items = []
    for hit in data.get("hits", []):
        title = hit.get("title")
        if not title:
            continue
        discussion = f"https://news.ycombinator.com/item?id={hit.get('objectID')}"
        items.append(
            {
                "title": title,
                "url": hit.get("url") or discussion,
                "discussion_url": discussion,
                "source": "Hacker News",
                "score": hit.get("points") or 0,
                "comments": hit.get("num_comments") or 0,
                "author": hit.get("author"),
                "published_at": hit.get("created_at"),
                "tags": [],
            }
        )
    return items


def fetch_devto(config):
    cfg = config["news"]
    data = export.fetch_json(
        DEVTO_URL,
        config,
        params={"top": cfg["devto_top_days"], "per_page": cfg["devto_limit"]},
    )
    items = []
    for art in data:
        if not art.get("title"):
            continue
        items.append(
            {
                "title": art["title"],
                "url": art.get("url"),
                "discussion_url": art.get("url"),
                "source": "DEV",
                "score": art.get("positive_reactions_count") or 0,
                "comments": art.get("comments_count") or 0,
                "author": (art.get("user") or {}).get("name"),
                "published_at": art.get("published_at"),
                "tags": (art.get("tag_list") or [])[:5],
            }
        )
    return items


def run(config):
    items = []
    errors = []

    for name, fetcher in (("Hacker News", fetch_hackernews), ("DEV", fetch_devto)):
        try:
            items.extend(fetcher(config))
        except RuntimeError as exc:
            errors.append(f"{name}: {exc}")

    if not items and errors:
        raise RuntimeError("; ".join(errors))

    items.sort(key=lambda i: i.get("published_at") or "", reverse=True)
    return export.save_report(
        OUTPUT_FILE,
        "Hacker News (Algolia) + DEV",
        items,
        {"errors": errors} if errors else None,
    )

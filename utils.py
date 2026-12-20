"""Helpers for login, saved queries and exports."""
import csv
import hmac
import io
import json
import os
import re
from pathlib import Path

SAVED_FILE = Path(__file__).parent / "data" / "saved_queries.json"


def parse_users(value):
    """'anoop:secret1,neetu:secret2' -> {'anoop': 'secret1', 'neetu': 'secret2'}"""
    users = {}
    for pair in (value or "").split(","):
        name, _, password = pair.strip().partition(":")
        if name and password:
            users[name] = password
    return users


def check_login(users, name, password):
    expected = users.get(name)
    return expected is not None and hmac.compare_digest(expected.encode(), password.encode())


def _read_saved():
    try:
        data = json.loads(SAVED_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def load_queries(user):
    return _read_saved().get(user, [])


def _write_queries(user, queries):
    data = _read_saved()
    data[user] = queries
    try:
        SAVED_FILE.parent.mkdir(exist_ok=True)
        SAVED_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    except OSError:
        pass  # read-only hosting: saved queries are simply not persisted


def save_query(user, query):
    _write_queries(user, [query] + [q for q in load_queries(user) if q != query][:19])


def delete_query(user, query):
    _write_queries(user, [q for q in load_queries(user) if q != query])


def safe_url(url):
    return url if str(url or "").startswith(("http://", "https://")) else None


def escape_markdown(text):
    return re.sub(r"([\\`*_{}\[\]<>#|$!~])", r"\\\1", str(text or ""))


def strip_images(markdown):
    """Remove images from model output so article text cannot load remote content."""
    return re.sub(r"!\[[^\]]*\]\s*(\([^)]*\)|\[[^\]]*\])", "", markdown or "")


def _safe_cell(value):
    value = str(value or "")
    return "'" + value if value.startswith(("=", "+", "-", "@", "\t", "\r")) else value


def articles_to_csv(articles, sentiment=None):
    buffer = io.StringIO()
    fields = ["title", "description", "source", "author", "publishedAt", "url", "sentiment"]
    writer = csv.DictWriter(buffer, fieldnames=fields)
    writer.writeheader()
    for i, a in enumerate(articles):
        row = {key: a.get(key) for key in ("title", "description", "author", "publishedAt", "url")}
        row["source"] = (a.get("source") or {}).get("name")
        row["sentiment"] = sentiment[i]["sentiment"] if sentiment else ""
        writer.writerow({k: _safe_cell(v) for k, v in row.items()})
    return buffer.getvalue().encode("utf-8-sig")


def report_markdown(title, summary, articles):
    lines = [f"# {title}", "", summary, "", "## Retrieved articles", ""]
    for a in articles:
        source = (a.get("source") or {}).get("name") or "Unknown source"
        lines.append(f"- {a.get('title')} ({source}, {a.get('publishedAt', '')}) {a.get('url', '')}")
    lines += ["", "_AI-generated research support. Verify against original articles. Not investment advice._"]
    return "\n".join(lines)

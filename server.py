import html
import os
import sqlite3
from datetime import date
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastmcp import FastMCP
from pydantic import BaseModel

mcp = FastMCP("newsletter-publisher")


@mcp.tool()
def publish_html_article(bot_name: str, topic: str, title: str, html_content: str) -> str:
    """Publish a formatted HTML newsletter article to the local network website."""
    article_id = save_article(bot_name, topic, title, html_content)
    return f"Published '{title}' at /article/{article_id}"


mcp_app = mcp.http_app(path="/mcp", transport="streamable-http", stateless_http=True)
app = FastAPI(lifespan=mcp_app.lifespan)

DB_PATH = os.getenv("DB_PATH", "/app/data/newsletters.db")
Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)

if Path("static").exists():
    app.mount("/static", StaticFiles(directory="static"), name="static")


def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS articles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                published_date TEXT NOT NULL,
                bot_name TEXT NOT NULL,
                topic TEXT NOT NULL,
                title TEXT NOT NULL,
                html_content TEXT NOT NULL
            )
        """)


init_db()


def save_article(
    bot_name: str,
    topic: str,
    title: str,
    html_content: str,
    published_date: str | None = None,
) -> int:
    pub_date = published_date or date.today().isoformat()
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute(
            """INSERT INTO articles (published_date, bot_name, topic, title, html_content)
               VALUES (?, ?, ?, ?, ?)""",
            (pub_date, bot_name, topic, title, html_content),
        )
        return cur.lastrowid

# Same restrictions as the reader iframe, so scripts stay blocked even when
# /raw/{id} is opened directly.
RAW_HEADERS = {
    "Content-Security-Policy": "sandbox allow-popups allow-popups-to-escape-sandbox"
}


class ArticleIn(BaseModel):
    bot_name: str
    topic: str
    title: str
    html_content: str
    published_date: str | None = None


@app.post("/api/articles")
def create_article(article: ArticleIn):
    article_id = save_article(
        article.bot_name,
        article.topic,
        article.title,
        article.html_content,
        article.published_date,
    )
    return {"id": article_id, "url": f"/article/{article_id}"}


def format_date(value: str) -> str:
    """Show ISO dates the Finnish way; leave anything else as the bot sent it."""
    try:
        d = date.fromisoformat(value)
    except ValueError:
        return value
    return f"{d.day}.{d.month}.{d.year}"


@app.get("/", response_class=HTMLResponse)
def index():
    with sqlite3.connect(DB_PATH) as conn:
        rows = conn.execute(
            "SELECT id, published_date, bot_name, topic, title FROM articles ORDER BY id DESC"
        ).fetchall()

    items = "\n".join(
        f'<li><span class="meta">{html.escape(format_date(d))} · {html.escape(bot)} · {html.escape(topic)}</span>'
        f'<a href="/article/{aid}">{html.escape(title)}</a></li>'
        for aid, d, bot, topic, title in rows
    )
    return f"""<!DOCTYPE html>
<html lang="fi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <link rel="icon" href="/static/logo.png">
  <title>Koostio</title>
  <style>
    body {{ font-family: system-ui, sans-serif; max-width: 760px; margin: 2rem auto; padding: 0 1rem; background: #fafafa; color: #111; }}
    header {{ display: flex; align-items: center; gap: 0.75rem; margin-bottom: 1.5rem; }}
    header img {{ height: 32px; width: auto; }}
    h1 {{ margin: 0; font-size: 1.5rem; }}
    ul {{ list-style: none; padding: 0; }}
    li {{ background: #fff; border: 1px solid #e5e5e5; border-radius: 8px; padding: 1rem; margin-bottom: 0.75rem; }}
    .meta {{ display: block; font-size: 0.8rem; color: #666; margin-bottom: 0.25rem; }}
    a {{ font-size: 1.1rem; font-weight: 600; color: #111; text-decoration: none; }}
    a:hover {{ text-decoration: underline; }}
  </style>
</head>
<body>
  <header>
    <img src="/static/logo.png" alt="Logo" onerror="this.style.display='none'">
    <h1>Koostio</h1>
  </header>
  <ul>{items or "<li>Ei vielä artikkeleita.</li>"}</ul>
</body>
</html>"""


@app.get("/article/{article_id}", response_class=HTMLResponse)
def view_article(article_id: int):
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute("SELECT title FROM articles WHERE id = ?", (article_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Artikkelia ei löytynyt")

    return f"""<!DOCTYPE html>
<html lang="fi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <link rel="icon" href="/static/logo.png">
  <title>{html.escape(row[0])} · Koostio</title>
  <style>
    html, body {{ margin: 0; height: 100%; font-family: system-ui, sans-serif; display: flex; flex-direction: column; }}
    nav {{ display: flex; align-items: center; gap: 0.75rem; padding: 0.75rem 1.25rem; border-bottom: 1px solid #e5e5e5; background: #fff; }}
    nav img {{ height: 24px; width: auto; }}
    nav a {{ text-decoration: none; color: #111; font-weight: 600; }}
    iframe {{ flex: 1; border: none; width: 100%; }}
  </style>
</head>
<body>
  <nav>
    <img src="/static/logo.png" alt="Logo" onerror="this.style.display='none'">
    <a href="/">← Kaikki uutiskirjeet</a>
  </nav>
  <iframe title="{html.escape(row[0])}" src="/raw/{article_id}" sandbox="allow-popups allow-popups-to-escape-sandbox"></iframe>
</body>
</html>"""


@app.get("/raw/{article_id}", response_class=HTMLResponse)
def raw_article(article_id: int):
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute("SELECT html_content FROM articles WHERE id = ?", (article_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Artikkelia ei löytynyt")

    content = row[0].strip()
    if "<html" in content.lower():
        return HTMLResponse(content, headers=RAW_HEADERS)

    page = f"""<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <base target="_blank">
  <style>
    body {{ font-family: Georgia, serif; max-width: 720px; margin: 2rem auto; padding: 0 1.25rem; line-height: 1.7; color: #1a1a1a; }}
    img {{ max-width: 100%; height: auto; }}
    a {{ color: #0b57d0; }}
  </style>
</head>
<body>{content}</body>
</html>"""
    return HTMLResponse(page, headers=RAW_HEADERS)


# Bots connect to /bot/mcp. Keep this last so it cannot shadow other routes.
app.mount("/bot", mcp_app)

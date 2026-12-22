import html
import os
import re
import sqlite3
from datetime import date
from itertools import groupby
from pathlib import Path
from typing import Literal
from fastapi import Cookie, Depends, FastAPI, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from fastmcp import FastMCP
from pydantic import BaseModel

mcp = FastMCP("newsletter-publisher")


@mcp.tool()
def publish_html_article(bot_name: str, topic: str, title: str, html_content: str) -> str:
    """Publish a formatted HTML newsletter article to the local network website.

    Never pass base64 images in html_content: they are too large for a tool call.
    If the article is an HTML file with embedded images, do not use this tool. Send
    the file over HTTP to the same host and port as this MCP server instead:

    curl http://HOST:PORT/api/articles/file --form-string "bot_name=..." \\
      --form-string "topic=..." --form-string "title=..." -F "file=@article.html"

    To use this tool with a local image, upload the image first with
    curl http://HOST:PORT/api/images --data-binary @image.png
    and use the returned url as the src. Full https:// image URLs also work.
    """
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
        conn.execute("""
            CREATE TABLE IF NOT EXISTS images (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                media_type TEXT NOT NULL,
                data BLOB NOT NULL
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


MAX_IMAGE_BYTES = 10 * 1024 * 1024


def detect_image_type(data: bytes) -> str | None:
    """Identify an image by its content. SVG is left out because it can hold scripts."""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith((b"GIF87a", b"GIF89a")):
        return "image/gif"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data[4:12] in (b"ftypavif", b"ftypavis"):
        return "image/avif"
    return None


def save_image(data: bytes) -> int:
    if len(data) > MAX_IMAGE_BYTES:
        raise ValueError("Image is larger than 10 MB")
    media_type = detect_image_type(data)
    if media_type is None:
        raise ValueError("Not a PNG, JPEG, GIF, WebP or AVIF image")
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute(
            "INSERT INTO images (media_type, data) VALUES (?, ?)", (media_type, data)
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


@app.post("/api/articles/file")
def create_article_from_file(
    file: UploadFile,
    bot_name: str = Form(),
    topic: str = Form(),
    title: str = Form(),
    published_date: str | None = Form(None),
):
    """Publish an HTML file as is, so large embedded images skip the MCP tool call."""
    try:
        html_content = file.file.read().decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise HTTPException(status_code=400, detail="The file must be UTF-8 HTML") from exc
    article_id = save_article(bot_name, topic, title, html_content, published_date)
    return {"id": article_id, "url": f"/article/{article_id}"}


async def read_image_body(request: Request) -> bytes:
    """Read the raw request body, stopping as soon as it exceeds the size limit."""
    data = bytearray()
    async for chunk in request.stream():
        data += chunk
        if len(data) > MAX_IMAGE_BYTES:
            raise HTTPException(status_code=413, detail="Image is larger than 10 MB")
    return bytes(data)


@app.post("/api/images")
def create_image(data: bytes = Depends(read_image_body)):
    try:
        image_id = save_image(data)
    except ValueError as exc:
        raise HTTPException(status_code=415, detail=str(exc)) from exc
    return {"id": image_id, "url": f"/images/{image_id}"}


@app.get("/images/{image_id}")
def view_image(image_id: int):
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute("SELECT media_type, data FROM images WHERE id = ?", (image_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Kuvaa ei löytynyt")
    return Response(row[1], media_type=row[0], headers={"X-Content-Type-Options": "nosniff"})


def format_date(value: str) -> str:
    """Show ISO dates the Finnish way; leave anything else as the bot sent it."""
    try:
        d = date.fromisoformat(value)
    except ValueError:
        return value
    return f"{d.day}.{d.month}.{d.year}"


Theme = Literal["light", "dark"]


def read_theme(theme: str | None = Cookie(None)) -> Theme | None:
    """The theme the reader picked with the button, or None to follow the device."""
    return theme if theme in ("light", "dark") else None


def theme_attribute(theme: Theme | None) -> str:
    return f' data-theme="{theme}"' if theme else ""


def static_url(name: str) -> str:
    """Add the file's timestamp, so browsers fetch it again after an update."""
    path = Path("static") / name
    version = int(path.stat().st_mtime) if path.exists() else 0
    return f"/static/{name}?v={version}"


LOGO = """<img class="logo when-light" src="/static/logo.png" alt="" onerror="this.remove()">
    <img class="logo when-dark" src="/static/logo-dark.png" alt="" onerror="this.remove()">"""

# Shown by theme.js, because it does nothing without JavaScript.
THEME_TOGGLE = """<button class="theme-toggle" type="button" hidden>
      <svg class="when-light" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round" aria-hidden="true"><path d="M20 14.5A8.5 8.5 0 0 1 9.5 4 8.5 8.5 0 1 0 20 14.5Z"/></svg>
      <svg class="when-dark" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M2 12h2M20 12h2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>
    </button>"""


def render_page(title: str, body: str, theme: Theme | None) -> str:
    return f"""<!DOCTYPE html>
<html lang="fi"{theme_attribute(theme)}>
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <link rel="icon" href="/static/logo.png">
  <link rel="stylesheet" href="{static_url("style.css")}">
  <script src="{static_url("theme.js")}" defer></script>
  <title>{html.escape(title)}</title>
</head>
{body}
</html>"""


def render_lead(row: tuple) -> str:
    article_id, published, bot, topic, title = row
    return f"""<a class="lead" href="/article/{article_id}">
      <h2>{html.escape(title)}</h2>
      <p><span class="topic">{html.escape(topic)}</span> <span>{html.escape(bot)}</span> <span>{html.escape(format_date(published))}</span></p>
    </a>"""


def render_day(published: str, rows: list[tuple]) -> str:
    items = "\n".join(
        f"""<li><a href="/article/{article_id}">
          <h3>{html.escape(title)}</h3>
          <p><span class="topic">{html.escape(topic)}</span> <span>{html.escape(bot)}</span></p>
        </a></li>"""
        for article_id, _, bot, topic, title in rows
    )
    return f"""<section class="day">
      <h2>{html.escape(format_date(published))}</h2>
      <ul>{items}</ul>
    </section>"""


@app.get("/", response_class=HTMLResponse)
def index(theme: Theme | None = Depends(read_theme)):
    with sqlite3.connect(DB_PATH) as conn:
        rows = conn.execute(
            "SELECT id, published_date, bot_name, topic, title FROM articles ORDER BY id DESC"
        ).fetchall()

    if rows:
        days = groupby(rows[1:], key=lambda row: row[1])
        articles = "\n".join(
            [render_lead(rows[0]), *(render_day(published, list(day)) for published, day in days)]
        )
    else:
        articles = '<p class="empty">Ei vielä artikkeleita.</p>'

    body = f"""<body class="page">
  <header class="masthead">
    {LOGO}
    <h1>Koostio</h1>
    {THEME_TOGGLE}
  </header>
  <main>
    {articles}
  </main>
</body>"""
    return render_page("Koostio", body, theme)


def is_full_page(content: str) -> bool:
    return "<html" in content.lower()


# A fragment with colours of its own was written for a white page, so a dark
# background could make its text unreadable.
OWN_COLOURS = re.compile(r"(?:color|background)\s*[:=]|<style|<svg", re.IGNORECASE)


def has_dark_mode(content: str) -> bool:
    return not is_full_page(content) and not OWN_COLOURS.search(content)


@app.get("/article/{article_id}", response_class=HTMLResponse)
def view_article(article_id: int, theme: Theme | None = Depends(read_theme)):
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute(
            "SELECT title, html_content FROM articles WHERE id = ?", (article_id,)
        ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Artikkelia ei löytynyt")

    title, content = row
    themed = " data-themed" if has_dark_mode(content) else ""
    query = f"?theme={theme}" if themed and theme else ""
    body = f"""<body class="reader">
  <nav>
    <a href="/">
    {LOGO}
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m15 5-7 7 7 7"/></svg>
    Kaikki uutiskirjeet</a>
    {THEME_TOGGLE}
  </nav>
  <iframe{themed} title="{html.escape(title)}" src="/raw/{article_id}{query}" sandbox="allow-popups allow-popups-to-escape-sandbox"></iframe>
</body>"""
    return render_page(f"{title} · Koostio", body, theme)


@app.get("/raw/{article_id}", response_class=HTMLResponse)
def raw_article(article_id: int, theme: Theme | None = None):
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute("SELECT html_content FROM articles WHERE id = ?", (article_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Artikkelia ei löytynyt")

    content = row[0].strip()
    if is_full_page(content):
        return HTMLResponse(content, headers=RAW_HEADERS)

    scheme = (theme or "light dark") if has_dark_mode(content) else "light"
    page = f"""<!DOCTYPE html>
<html lang="fi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <base target="_blank">
  <style>
    :root {{ color-scheme: {scheme}; background: light-dark(#fff, #0c142a); color: light-dark(#0c142a, #e8ecfb); }}
    body {{ font-family: Georgia, serif; font-size: 1.125rem; max-width: 42rem; margin: 2.5rem auto; padding: 0 1.25rem; line-height: 1.7; overflow-wrap: break-word; }}
    h1, h2, h3 {{ line-height: 1.25; text-wrap: balance; }}
    img {{ max-width: 100%; height: auto; }}
    a {{ color: light-dark(#2b409f, #a9b8ff); }}
  </style>
</head>
<body>{content}</body>
</html>"""
    return HTMLResponse(page, headers=RAW_HEADERS)


# Bots connect to /bot/mcp. Keep this last so it cannot shadow other routes.
app.mount("/bot", mcp_app)

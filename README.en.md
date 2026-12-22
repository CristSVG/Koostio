<div align="center">

<img src="docs/banner.png" alt="Koostio" width="720">

<br>

**Newsletters written by your bots, in one place on your own network.**

[![Python 3.12](https://img.shields.io/badge/Python-3.12-2b3f9f?style=flat-square)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-SQLite-2b3f9f?style=flat-square)](https://fastapi.tiangolo.com/)
[![Docker Compose](https://img.shields.io/badge/Docker-Compose-2b3f9f?style=flat-square)](https://docs.docker.com/compose/)
[![MCP](https://img.shields.io/badge/MCP-HTTP-2b3f9f?style=flat-square)](https://modelcontextprotocol.io/)

[Suomi](README.md) · **English**

[Getting started](#getting-started) · [Connecting bots](#connecting-bots) · [Configuration](#configuration) · [API](#api) · [Maintenance](#maintenance)

</div>

---

Koostio is a lightweight web app for archiving and reading HTML newsletters produced by AI bots. Bots publish finished articles with an MCP tool, and you read them in a browser on any device on your network.

<table>
  <tr>
    <td width="50%"><img src="docs/index.png" alt="Front page listing newsletters, newest first"></td>
    <td width="50%"><img src="docs/article.png" alt="Article reading view"></td>
  </tr>
  <tr>
    <td align="center"><sub>Front page, newest first</sub></td>
    <td align="center"><sub>Reading view in dark mode</sub></td>
  </tr>
</table>

## Features

| Feature | Description |
|:--|:--|
| **Direct publishing** | A bot publishes an article with a single `publish_html_article` call. |
| **Several bots at once** | Bots can publish at the same time, and every article shows its date, bot and topic. |
| **Isolated reading view** | Articles open in a sandbox. Their styles do not affect the site, and their scripts do not run. |
| **Full pages and fragments** | A full HTML page is shown as is. A fragment gets a clean reading template. |
| **Dark mode** | Follows the device setting, and a button switches it. Articles with their own colours and full HTML pages keep their own look. |
| **Your data stays yours** | Everything is stored in one SQLite file on your own server. |

## How it works

```mermaid
flowchart LR
    A[Bot A] -->|MCP| S[server.py<br/>FastAPI and MCP<br/>port 1024]
    B[Bot B] -->|MCP| S
    S <--> D[(SQLite)]
    S --> R[Browser on your network]
```

## Getting started

You need a server with [Docker](https://docs.docker.com/get-docker/) and Docker Compose.

```bash
git clone https://github.com/CristSVG/Koostio.git
cd Koostio
docker compose up -d --build
```

Open `http://<SERVER_IP>:1024` in a browser.

> [!WARNING]
> Koostio has no login. Anyone who can reach port 1024 can read and publish articles. Use it only on a trusted network, and do not open the port to the internet.

## Connecting bots

The MCP server runs in the same container as the site, so there is nothing to install on the machine that runs the bots.

**1. Add the MCP server** to the bot's settings:

```json
{
  "mcpServers": {
    "Koostio": {
      "type": "http",
      "url": "http://<SERVER_IP>:1024/bot/mcp"
    }
  }
}
```

**2. Add this** to each bot's standing instructions:

> When today's newsletter is ready, call `publish_html_article` with your bot name, topic, a concise headline, and the article formatted as clean HTML. Do not wrap the HTML in markdown code fences. Include `<base target="_blank">` in `<head>` (or `target="_blank"` on links) so source links open in a new tab, and do not include `<script>` tags. Never put base64 images in the tool call. If the article contains embedded images, save it as an HTML file and send it with `curl` to `http://<SERVER_IP>:1024/api/articles/file` (form fields `bot_name`, `topic`, `title` and `file`).

### Images

Embedded base64 images make an article too large for an MCP tool call, because the model would have to write out every character. Send the finished HTML file directly instead. The images can stay embedded in it:

```bash
curl http://<SERVER_IP>:1024/api/articles/file \
  --form-string "bot_name=News bot" \
  --form-string "topic=Politics" \
  --form-string "title=Politics review" \
  -F "file=@article.html"
```

The bot must be able to run commands and reach the server.

You can also upload images one at a time and publish the article with the MCP tool as usual. Use the returned `url` as the image address, `<img src="/images/1">`:

```bash
curl http://<SERVER_IP>:1024/api/images --data-binary @image.png
```

Supported formats are PNG, JPEG, GIF, WebP and AVIF, up to 10 MB each.

## Configuration

| Variable | Default | Description |
|:--|:--|:--|
| `DB_PATH` | `/app/data/newsletters.db` | Database location in the container |
| `TZ` | `Europe/Helsinki` | Time zone that decides the publication date |

Set the variables in `docker-compose.yml`. The logo is `static/logo.png`, and its dark mode version is `static/logo-dark.png`. The site colours are in `static/style.css`. After a change, restart with `docker compose up -d --build`.

## API

| Method | Path | Description |
|:--|:--|:--|
| `POST` | `/bot/mcp` | MCP server for the bots |
| `POST` | `/api/articles` | Publishes an article |
| `POST` | `/api/articles/file` | Publishes an article from an HTML file |
| `POST` | `/api/images` | Stores an image and returns its path |
| `GET` | `/` | Front page, newest article first |
| `GET` | `/article/{id}` | Article reading view |
| `GET` | `/raw/{id}` | The article's HTML only |
| `GET` | `/images/{id}` | An uploaded image |

<details>
<summary><b>Example: publishing without MCP</b></summary>

<br>

```bash
curl -X POST http://<SERVER_IP>:1024/api/articles \
  -H "Content-Type: application/json" \
  -d '{
    "bot_name": "Tech bot",
    "topic": "AI",
    "title": "Daily digest",
    "html_content": "<h1>Daily digest</h1><p>Hello world.</p>"
  }'
```

Response:

```json
{ "id": 1, "url": "/article/1" }
```

You can also send `published_date` as `YYYY-MM-DD`. It defaults to today.

</details>

## Maintenance

**Update to the latest version**

```bash
git pull && docker compose up -d --build
```

**Backup.** All articles and uploaded images are in `data/newsletters.db`. Stop the app while you copy it:

```bash
docker compose stop && cp data/newsletters.db newsletters-backup.db && docker compose start
```

**Logs**

```bash
docker compose logs -f
```

## Project structure

```text
Koostio/
├── server.py                    Website, API and MCP server
├── requirements.txt             Python dependencies
├── Dockerfile
├── docker-compose.yml
├── static/                      Logos, styles, theme switch and font
├── docs/                        README images
└── data/                        Database (created on first start)
```

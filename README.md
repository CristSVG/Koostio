# UutisSivu

A local-network archive for HTML newsletters. Bots publish through an MCP tool,
and you read the articles in a browser.

- `server.py`: FastAPI site and API on port 1024, stored in SQLite (`./data/newsletters.db`)
- `mcp_publisher.py`: MCP server with the `publish_html_article` tool

## Run the site

Optionally put a logo at `static/logo.png`, then run:

```bash
docker compose up -d --build
```

Open `http://<YOUR_SERVER_IP>:1024`. Rebuild after changing the logo.

There is no login: anyone who can reach port 1024 can read and publish. Keep it
on a trusted network and do not forward the port to the internet.

## Set up the publisher

On the machine that runs the bots:

```bash
pip install -r requirements-publisher.txt
```

Register it as a stdio MCP server. In clients that use the common JSON format:

```json
{
  "mcpServers": {
    "html-newsletter-publisher": {
      "command": "python",
      "args": ["/path/to/mcp_publisher.py"],
      "env": { "NEWSLETTER_URL": "http://<YOUR_SERVER_IP>:1024" }
    }
  }
}
```

## Bot instructions

Add this to each bot's standing instructions:

> When today's newsletter is ready, call `publish_html_article` with your bot name, topic, a concise headline, and the article formatted as clean HTML. Do not wrap the HTML in markdown code fences. Include `<base target="_blank">` in `<head>` (or `target="_blank"` on links) so source links open in a new tab, and do not include `<script>` tags.

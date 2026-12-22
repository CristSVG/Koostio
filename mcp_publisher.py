import os

import httpx
from mcp.server.mcpserver import MCPServer

mcp = MCPServer("html-newsletter-publisher")
# Set NEWSLETTER_URL to your Docker host's LAN address.
BASE_URL = os.getenv("NEWSLETTER_URL", "http://192.168.1.50:1024").rstrip("/")


@mcp.tool()
def publish_html_article(bot_name: str, topic: str, title: str, html_content: str) -> str:
    """Publish a formatted HTML newsletter article to the local network website."""
    res = httpx.post(
        f"{BASE_URL}/api/articles",
        json={
            "bot_name": bot_name,
            "topic": topic,
            "title": title,
            "html_content": html_content,
        },
        timeout=15.0,
    )
    res.raise_for_status()
    data = res.json()
    return f"Published '{title}' at {BASE_URL}{data['url']}"


if __name__ == "__main__":
    mcp.run()

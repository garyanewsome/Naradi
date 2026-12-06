"""Web search and reading a page."""

from app import web


def web_search(query: str, max_results: int = 5, **_ignored) -> str:
    return web.search(query, max_results)


def read_webpage(url: str, **_ignored) -> str:
    return web.read_page(url)


TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "web_search",
            "description": (
                "Search the web. Use for things you don't reliably know or that may have "
                "changed: what gear/amp/pedals an artist used on a song, product details, "
                "current facts. Returns titles, links and snippets; use read_webpage on a "
                "result if you need its full text."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "What to search for, e.g. 'The Midnights Heart Worth Breaking guitar amp pedals'"},
                    "max_results": {"type": "integer", "description": "How many results (default 5, max 8)"},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_webpage",
            "description": "Fetch one web page (a URL from web_search results or given by the user) and return its text.",
            "parameters": {
                "type": "object",
                "properties": {"url": {"type": "string", "description": "The full http(s) URL"}},
                "required": ["url"],
            },
        },
    },
]


HANDLERS = {
    "web_search": web_search,
    "read_webpage": read_webpage,
}


GROUPS: dict[str, list[str]] = {
    "web": ["web_search", "read_webpage"],
}


KEYWORDS: dict[str, list[str]] = {
    "web": [
        "search the web", "search online", "search the internet", "web search", "google", "look up", "look it up",
        "lookup", "online", "internet", "on the web", "find out", "latest", "news about",
    ],
}

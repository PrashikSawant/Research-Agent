"""
web_search.py
The actual function that searches the live internet using DuckDuckGo.
"""

from ddgs import DDGS


def search_web(query: str, max_results: int = 5) -> str:
    """
    Searches the web for a query and returns a readable summary of results.
    Returns a clear error message (not a crash) if the search fails.
    """
    try:
        results = DDGS().text(query, max_results=max_results)

        if not results:
            return f"No search results found for '{query}'."

        formatted = []
        for i, r in enumerate(results, start=1):
            title = r.get("title", "No title")
            link = r.get("href", r.get("url", "No link"))
            snippet = r.get("body", "No description")
            formatted.append(f"{i}. {title}\n   {snippet}\n   Source: {link}")

        return "\n\n".join(formatted)

    except Exception as e:
        return (
            f"Web search is temporarily unavailable (Error: {e}). "
            f"This can happen because the search library is unofficial "
            f"and sometimes gets rate-limited. Please answer from your "
            f"own knowledge if possible, and mention that live search failed."
        )
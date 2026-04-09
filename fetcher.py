"""Fetch URL contents asynchronously. Returns text content or error."""
import asyncio
import re
import httpx

# Skip URLs that are unlikely to contain useful text
SKIP_PATTERNS = [".pdf", ".xlsx", ".xls", ".doc", ".docx", ".pptx", ".zip", ".png", ".jpg", ".jpeg", ".gif"]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "de-DE,de;q=0.9,en;q=0.5",
}


def extract_text_from_html(html: str, max_chars: int = 8000) -> str:
    """Extract readable text from HTML, stripping tags and excess whitespace."""
    # Remove script/style/noscript blocks
    text = re.sub(r'<(script|style|noscript)[^>]*>.*?</\1>', '', html, flags=re.DOTALL | re.IGNORECASE)
    # Remove nav/header/footer/aside blocks (navigation noise)
    text = re.sub(r'<(nav|header|footer|aside)[^>]*>.*?</\1>', '', text, flags=re.DOTALL | re.IGNORECASE)
    # Remove HTML tags
    text = re.sub(r'<[^>]+>', ' ', text)
    # Decode common HTML entities
    text = text.replace('&amp;', '&').replace('&lt;', '<').replace('&gt;', '>')
    text = text.replace('&nbsp;', ' ').replace('&quot;', '"').replace('&#39;', "'")
    # Collapse whitespace
    text = re.sub(r'\s+', ' ', text).strip()
    return text[:max_chars]


async def fetch_url(client: httpx.AsyncClient, url: str, semaphore: asyncio.Semaphore) -> dict:
    """Fetch a single URL and return its text content."""
    # Skip binary files
    if any(url.lower().endswith(ext) for ext in SKIP_PATTERNS):
        return {"url": url, "status": "skipped", "content": None, "reason": "binary file"}

    async with semaphore:
        try:
            resp = await client.get(url, headers=HEADERS, follow_redirects=True, timeout=15)
            if resp.status_code >= 400:
                return {"url": url, "status": "error", "content": None, "reason": f"HTTP {resp.status_code}"}

            content_type = resp.headers.get("content-type", "")
            if "text/html" not in content_type and "text/plain" not in content_type:
                return {"url": url, "status": "skipped", "content": None, "reason": f"content-type: {content_type}"}

            text = extract_text_from_html(resp.text)
            if len(text) < 50:
                return {"url": url, "status": "empty", "content": None, "reason": "page too short"}

            return {"url": url, "status": "ok", "content": text, "reason": None}

        except (httpx.HTTPError, httpx.TimeoutException, Exception) as e:
            return {"url": url, "status": "error", "content": None, "reason": str(e)[:200]}


async def fetch_all_urls(urls: list[str], max_concurrent: int = 10) -> dict[str, dict]:
    """Fetch all URLs and return a dict mapping URL -> fetch result."""
    semaphore = asyncio.Semaphore(max_concurrent)
    results = {}

    # Deduplicate
    unique_urls = list(set(u for u in urls if u and u.startswith("http")))

    async with httpx.AsyncClient() as client:
        tasks = {url: fetch_url(client, url, semaphore) for url in unique_urls}
        for url, coro in tasks.items():
            results[url] = await coro

    return results

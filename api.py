"""Perplexity Sonar API client."""
import json
import httpx
import asyncio
from config import PERPLEXITY_API_KEY, PERPLEXITY_MODEL, PERPLEXITY_API_URL
from prompt import SYSTEM_PROMPT, build_query

MAX_RETRIES = 4
RETRY_BASE_DELAY = 10  # seconds; doubles on each retry (10, 20, 40, 80)

# JSON Schema for structured output – forces valid JSON from Perplexity
RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "gefundene_gremien": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "zugehoerige_kommune": {"type": "string"},
                    "typ": {"type": "string"},
                    "status": {"type": "string", "enum": ["aktiv", "aufgelöst", "unklar"]},
                    "gruendungsjahr": {"type": ["string", "null"]},
                    "klima_mandat": {"type": ["string", "null"]},
                    "beschreibung": {"type": ["string", "null"]},
                    "primaerquelle_url": {"type": ["string", "null"]},
                    "kontakt_email": {"type": ["string", "null"]},
                    "kontakt_telefon": {"type": ["string", "null"]},
                    "kontakt_person": {"type": ["string", "null"]},
                },
                "required": ["name", "zugehoerige_kommune", "typ", "status"],
            },
        },
        "konfidenz": {"type": "string", "enum": ["hoch", "mittel", "niedrig"]},
        "keine_ergebnisse_bemerkung": {"type": ["string", "null"]},
    },
    "required": ["gefundene_gremien", "konfidenz"],
}


async def search_klimarat(
    client: httpx.AsyncClient,
    gemeinde: str,
    bundesland: str,
    typ: str = "Stadt",
    semaphore: asyncio.Semaphore | None = None,
) -> dict:
    """Query Perplexity Sonar for a single municipality."""
    sem = semaphore or asyncio.Semaphore(1)
    async with sem:
        payload = {
            "model": PERPLEXITY_MODEL,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": build_query(gemeinde, bundesland, typ)},
            ],
            "temperature": 0.1,
            "max_tokens": 1500,
            "response_format": {
                "type": "json_schema",
                "json_schema": {"schema": RESPONSE_SCHEMA},
            },
        }
        headers = {
            "Authorization": f"Bearer {PERPLEXITY_API_KEY}",
            "Content-Type": "application/json",
        }

        last_error = None
        for attempt in range(MAX_RETRIES):
            try:
                resp = await client.post(PERPLEXITY_API_URL, json=payload, headers=headers, timeout=45)

                if resp.status_code == 429:
                    retry_after = int(resp.headers.get("Retry-After", RETRY_BASE_DELAY * (2 ** attempt)))
                    print(f"\n  [429] {gemeinde}: waiting {retry_after}s (attempt {attempt+1}/{MAX_RETRIES})")
                    await asyncio.sleep(retry_after)
                    continue

                resp.raise_for_status()
                data = resp.json()

                content = data["choices"][0]["message"]["content"]
                result = json.loads(content)
                citations = data.get("citations", [])

                return {
                    "gemeinde": gemeinde,
                    "bundesland": bundesland,
                    "gefundene_gremien": result.get("gefundene_gremien", []),
                    "konfidenz": result.get("konfidenz"),
                    "keine_ergebnisse_bemerkung": result.get("keine_ergebnisse_bemerkung"),
                    "citations": citations,
                }

            except (httpx.HTTPError, json.JSONDecodeError, KeyError, IndexError) as e:
                last_error = e
                break

        return {
            "gemeinde": gemeinde,
            "bundesland": bundesland,
            "gefundene_gremien": [],
            "konfidenz": None,
            "error": str(last_error),
        }

"""
Step 2: Validate search results by fetching source URLs and verifying with GPT-5-nano.

Reads results from results/ergebnisse_raw.json (output of main.py step 1).
Writes validated results to results/verified/.

Usage:
    uv run validate.py              # Validate all results
    uv run validate.py --test       # Validate first 3 Gremien only
"""
import asyncio
import json
import argparse
import re
import httpx
from tqdm import tqdm
from pathlib import Path

from config import OPENAI_API_KEY, OPENAI_MODEL, OPENAI_API_URL, MAX_CONCURRENCY
from fetcher import fetch_all_urls
from main import clean_field, build_klimarat_table, generate_html_table
import pandas as pd

RESULTS_DIR = Path(__file__).parent / "results"
VERIFIED_DIR = RESULTS_DIR / "verified"
URL_CACHE_FILE = RESULTS_DIR / "url_cache.json"

VALIDATION_SYSTEM_PROMPT = """Du bist ein Faktenprüfer. Du erhältst:
1. Eine Beschreibung eines Klimarats/Klimabeirats einer deutschen Kommune
2. Den Inhalt mehrerer Webseiten, die als Quellen dienen sollen

Deine Aufgabe:
- Prüfe, ob die Beschreibung durch die Quellen bestätigt wird
- Identifiziere welche Quellen tatsächlich relevant sind (das Gremium erwähnen oder belegen)
- Identifiziere Aussagen in der Beschreibung, die NICHT durch Quellen belegt sind

Antworte im JSON-Format:
{
  "verifiziert": "ja" / "teilweise" / "nein",
  "begruendung": "Kurze Begründung (1-2 Sätze)",
  "relevante_quellen": ["url1", "url2"],
  "nicht_belegte_aussagen": ["Aussage 1", "Aussage 2"] oder [],
  "korrigierte_beschreibung": "Falls nötig, korrigierte Version der Beschreibung, sonst null",
  "korrigiertes_mandat": "Falls nötig, korrigiertes Mandat, sonst null"
}

Regeln:
- Eine Quelle ist relevant, wenn sie das Gremium namentlich erwähnt ODER dessen Existenz/Arbeit belegt
- "ja" = Kernaussagen (Existenz, Name, Kommune, Typ) sind belegt
- "teilweise" = Gremium existiert laut Quellen, aber Details (Jahr, Zusammensetzung etc.) nicht alle belegbar
- "nein" = Keine Quelle bestätigt die Existenz dieses Gremiums
- Sei streng aber fair: Wenn eine Quelle das Gremium klar erwähnt, ist "ja" oder "teilweise" richtig"""


def build_validation_prompt(gremium: dict, fetched_sources: list[dict]) -> str:
    """Build the user prompt for validating one Gremium."""
    name = gremium.get("name", "Unbekannt")
    kommune = gremium.get("zugehoerige_kommune", "")
    mandat = clean_field(gremium.get("klima_mandat"))
    beschreibung = clean_field(gremium.get("beschreibung"))

    prompt = f"""Zu prüfendes Gremium:
- Name: {name}
- Kommune: {kommune}
- Typ: {gremium.get('typ', '')}
- Status: {gremium.get('status', '')}
- Klima-Mandat: {mandat}
- Beschreibung: {beschreibung}

Quellen:
"""
    # Prioritize primary source, then up to 4 more — cap at 5 to keep prompt manageable
    purl = clean_field(gremium.get("primaerquelle_url"))
    ok_sources = [s for s in fetched_sources if s["status"] == "ok" and s["content"]]
    ok_sources.sort(key=lambda s: 0 if s["url"] == purl else 1)
    ok_sources = ok_sources[:5]

    for src in ok_sources:
        content = src["content"][:6000]
        prompt += f"\n--- Quelle: {src['url']} ---\n{content}\n"

    if not ok_sources:
        prompt += "\nKEINE der Quellen konnte abgerufen werden.\n"

    return prompt


DEBUG_DIR = RESULTS_DIR / "debug"


def save_debug(gremium: dict, user_prompt: str, llm_response: str | None, fetched_sources: list[dict]):
    """Save intermediate steps to results/debug/<name>.json."""
    DEBUG_DIR.mkdir(parents=True, exist_ok=True)
    safe_name = re.sub(r'[^\w\-]', '_', gremium.get("name", "unbekannt"))[:60]
    path = DEBUG_DIR / f"{safe_name}.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump({
            "gremium": gremium,
            "fetched_sources": [
                {"url": s["url"], "status": s["status"], "content_sent_to_llm": (s.get("content") or "")[:3000]}
                for s in fetched_sources
            ],
            "prompt_system": VALIDATION_SYSTEM_PROMPT,
            "prompt_user": user_prompt,
            "llm_response": llm_response,
        }, f, ensure_ascii=False, indent=2)


async def validate_gremium(
    client: httpx.AsyncClient,
    gremium: dict,
    fetched_sources: list[dict],
    semaphore: asyncio.Semaphore,
    debug: bool = False,
) -> dict:
    """Validate a single Gremium against its fetched sources using gpt-4o-mini."""

    # If no sources could be fetched at all, mark as not verifiable
    reachable = [s for s in fetched_sources if s["status"] == "ok"]
    if not reachable:
        if debug:
            save_debug(gremium, "", None, fetched_sources)
        return {
            **gremium,
            "validierung": "nicht_pruefbar",
            "validierung_begruendung": "Keine der Quellen konnte abgerufen werden",
            "relevante_quellen": [],
            "nicht_belegte_aussagen": [],
        }

    user_prompt = build_validation_prompt(gremium, fetched_sources)

    async with semaphore:
        payload = {
            "model": OPENAI_MODEL,
            "messages": [
                {"role": "system", "content": VALIDATION_SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.1,
            "max_tokens": 800,
            "response_format": {"type": "json_object"},
        }
        headers = {
            "Authorization": f"Bearer {OPENAI_API_KEY}",
            "Content-Type": "application/json",
        }

        try:
            resp = await client.post(OPENAI_API_URL, json=payload, headers=headers, timeout=30)
            if not resp.is_success:
                body = resp.text[:500]
                raise Exception(f"HTTP {resp.status_code}: {body}")
            data = resp.json()

            content = data["choices"][0]["message"]["content"]
            if not content or not content.strip():
                raise Exception(f"Empty model response. finish_reason={data['choices'][0].get('finish_reason')} usage={data.get('usage')}")
            result = json.loads(content)

            if debug:
                save_debug(gremium, user_prompt, content, fetched_sources)

            return {
                **gremium,
                "validierung": result.get("verifiziert", "unklar"),
                "validierung_begruendung": result.get("begruendung"),
                "relevante_quellen": result.get("relevante_quellen", []),
                "nicht_belegte_aussagen": result.get("nicht_belegte_aussagen", []),
                "korrigierte_beschreibung": result.get("korrigierte_beschreibung"),
                "korrigiertes_mandat": result.get("korrigiertes_mandat"),
            }

        except Exception as e:
            import traceback
            msg = str(e) or traceback.format_exc()
            if debug:
                save_debug(gremium, user_prompt, f"ERROR: {msg}", fetched_sources)
            return {
                **gremium,
                "validierung": "fehler",
                "validierung_begruendung": msg[:500],
                "relevante_quellen": [],
                "nicht_belegte_aussagen": [],
            }


async def run_validation(search_results: list[dict], test_mode: bool = False, debug: bool = False):
    """Run the full validation pipeline."""

    # 1. Collect all Gremien and their URLs
    gremien_with_urls = []
    for r in search_results:
        citations = r.get("citations", [])
        for g in r.get("gefundene_gremien", []):
            urls = list(citations)  # copy
            purl = clean_field(g.get("primaerquelle_url"))
            if purl.startswith("http") and purl not in urls:
                urls.insert(0, purl)
            gremien_with_urls.append({"gremium": g, "urls": urls, "gesucht_in": r["gemeinde"], "bundesland": r["bundesland"]})

    if test_mode:
        gremien_with_urls = gremien_with_urls[:3]

    print(f"\n=== Validation Step ===")
    print(f"Gremien to validate: {len(gremien_with_urls)}")

    # 2. Collect all unique URLs to fetch
    all_urls = []
    for item in gremien_with_urls:
        all_urls.extend(item["urls"])
    unique_urls = list(set(u for u in all_urls if u and u.startswith("http")))
    print(f"Unique URLs to fetch: {len(unique_urls)}")

    # 3. Fetch URLs (with disk cache)
    cache: dict = {}
    if URL_CACHE_FILE.exists():
        with open(URL_CACHE_FILE, encoding="utf-8") as f:
            cache = json.load(f)

    missing = [u for u in unique_urls if u not in cache]
    if missing:
        print(f"Fetching {len(missing)} new URLs ({len(unique_urls)-len(missing)} cached)...")
        newly_fetched = await fetch_all_urls(missing, max_concurrent=10)
        cache.update(newly_fetched)
        URL_CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(URL_CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump(cache, f, ensure_ascii=False, indent=2)
    else:
        print(f"All {len(unique_urls)} URLs from cache.")

    fetched = {u: cache[u] for u in unique_urls if u in cache}
    ok = sum(1 for v in fetched.values() if v["status"] == "ok")
    print(f"  Reachable: {ok}/{len(unique_urls)}")

    # 4. Validate each Gremium
    print(f"Validating with {OPENAI_MODEL}..." + (" [debug mode]" if debug else ""))
    semaphore = asyncio.Semaphore(MAX_CONCURRENCY)
    validated = []

    async with httpx.AsyncClient() as client:
        tasks = []
        for item in gremien_with_urls:
            sources = [fetched.get(url, {"url": url, "status": "not_fetched", "content": None, "reason": "not in fetch list"})
                       for url in item["urls"]]
            task = validate_gremium(client, item["gremium"], sources, semaphore, debug=debug)
            tasks.append((item, task))

        pbar = tqdm(total=len(tasks), desc="Validating")
        for item, coro in tasks:
            result = await coro
            result["gesucht_in"] = item["gesucht_in"]
            result["bundesland"] = item["bundesland"]
            validated.append(result)
            status_icon = {"ja": "✓", "teilweise": "~", "nein": "✗", "nicht_pruefbar": "?", "fehler": "⚠"}.get(
                result.get("validierung", ""), "?"
            )
            pbar.set_postfix_str(f"{result.get('name', '?')} {status_icon}")
            pbar.update(1)
        pbar.close()

    return validated, fetched


def save_verified_results(validated: list[dict], fetched: dict):
    """Save verified results to separate directory."""
    VERIFIED_DIR.mkdir(parents=True, exist_ok=True)

    # Full JSON
    json_path = VERIFIED_DIR / "verifiziert_raw.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(validated, f, ensure_ascii=False, indent=2)

    # Build results for output: only verified + nicht_pruefbar
    accepted = [v for v in validated if v.get("validierung") in ("ja", "teilweise", "nicht_pruefbar")]
    rejected = [v for v in validated if v.get("validierung") in ("nein", "fehler")]

    # CSV
    rows = []
    for v in accepted:
        # Use corrected text if available
        beschreibung = v.get("korrigierte_beschreibung") or v.get("beschreibung")
        mandat = v.get("korrigiertes_mandat") or v.get("klima_mandat")
        quellen = v.get("relevante_quellen", [])

        rows.append({
            "name": v.get("name"),
            "zugehoerige_kommune": v.get("zugehoerige_kommune"),
            "gesucht_in": v.get("gesucht_in"),
            "bundesland": v.get("bundesland"),
            "typ": v.get("typ"),
            "status": v.get("status"),
            "gruendungsjahr": v.get("gruendungsjahr"),
            "klima_mandat": mandat,
            "beschreibung": beschreibung,
            "primaerquelle_url": v.get("primaerquelle_url"),
            "kontakt_email": v.get("kontakt_email"),
            "kontakt_person": v.get("kontakt_person"),
            "validierung": v.get("validierung"),
            "validierung_begruendung": v.get("validierung_begruendung"),
            "relevante_quellen": "; ".join(quellen) if quellen else None,
            "nicht_belegte_aussagen": "; ".join(v.get("nicht_belegte_aussagen", [])) or None,
        })

    df = pd.DataFrame(rows)
    csv_path = VERIFIED_DIR / "verifiziert.csv"
    df.to_csv(csv_path, index=False, encoding="utf-8")

    # HTML
    html_path = VERIFIED_DIR / "verifiziert.html"
    generate_verified_html(accepted, rejected, html_path)

    # Summary
    n_ja = sum(1 for v in validated if v.get("validierung") == "ja")
    n_teil = sum(1 for v in validated if v.get("validierung") == "teilweise")
    n_nein = sum(1 for v in validated if v.get("validierung") == "nein")
    n_unp = sum(1 for v in validated if v.get("validierung") == "nicht_pruefbar")
    n_err = sum(1 for v in validated if v.get("validierung") == "fehler")

    print(f"\n--- Validierungs-Ergebnisse ---")
    print(f"  Verifiziert:        {n_ja}")
    print(f"  Teilweise:          {n_teil}")
    print(f"  Nicht verifiziert:  {n_nein}")
    print(f"  Nicht prüfbar:      {n_unp}")
    print(f"  Fehler:             {n_err}")
    print(f"\nDateien:")
    print(f"  {csv_path}")
    print(f"  {json_path}")
    print(f"  {html_path}")


def generate_verified_html(accepted: list[dict], rejected: list[dict], path: Path):
    """Generate HTML for verified results with validation badges."""
    import html as html_lib

    def esc(val):
        v = clean_field(val)
        return html_lib.escape(v) if v else ""

    rows_html = ""
    for idx, v in enumerate(accepted):
        beschreibung = esc(v.get("korrigierte_beschreibung") or v.get("beschreibung"))
        mandat = esc(v.get("korrigiertes_mandat") or v.get("klima_mandat"))

        # Validation badge
        val_status = v.get("validierung", "")
        val_class = {"ja": "val-ja", "teilweise": "val-teil", "nicht_pruefbar": "val-unp"}.get(val_status, "val-unp")
        val_label = {"ja": "verifiziert", "teilweise": "teilweise verifiziert", "nicht_pruefbar": "nicht prüfbar"}.get(val_status, val_status)

        # Only relevant sources
        quellen_html = ""
        for i, url in enumerate(v.get("relevante_quellen", []), 1):
            if url and url.startswith("http"):
                quellen_html += f'<a href="{html_lib.escape(url)}" target="_blank">[{i}]</a> '

        purl = clean_field(v.get("primaerquelle_url"))
        if purl.startswith("http"):
            quellen_html = f'<a href="{html_lib.escape(purl)}" target="_blank">Webseite</a> ' + quellen_html

        if not quellen_html:
            quellen_html = "<em>Keine erreichbaren Quellen</em>"

        kontakt = ""
        email = esc(v.get("kontakt_email"))
        person = esc(v.get("kontakt_person"))
        if person:
            kontakt = person
        if email:
            kontakt += f'{"<br>" if kontakt else ""}<a href="mailto:{email}">{email}</a>'

        status_class = {"aktiv": "status-aktiv", "aufgelöst": "status-aufgeloest"}.get(
            str(v.get("status", "")), "status-unklar"
        )

        nicht_belegt_html = ""
        for a in v.get("nicht_belegte_aussagen", []):
            if a:
                nicht_belegt_html += f"<li>{html_lib.escape(a)}</li>"
        if nicht_belegt_html:
            nicht_belegt_html = f'<h4>Nicht belegte Aussagen</h4><ul class="unbacked">{nicht_belegt_html}</ul>'

        rows_html += f"""<tr class="row-main" onclick="toggleDetail('vd-{idx}')">
            <td><strong>{esc(v.get('name'))}</strong></td>
            <td>{esc(v.get('zugehoerige_kommune')) or esc(v.get('gesucht_in'))}</td>
            <td>{esc(v.get('bundesland'))}</td>
            <td>{esc(v.get('typ'))}</td>
            <td><span class="{status_class}">{esc(v.get('status'))}</span></td>
            <td><span class="{val_class}">{val_label}</span></td>
            <td>{mandat[:100] + '...' if len(mandat) > 100 else mandat}</td>
            <td>{kontakt}</td>
        </tr>
        <tr class="row-detail" id="vd-{idx}">
            <td colspan="8">
                <div class="detail-grid">
                    <div class="detail-section">
                        <h4>Klima-Mandat</h4>
                        <p>{mandat or '<em>Nicht angegeben</em>'}</p>
                        <h4 style="margin-top:12px">Validierung</h4>
                        <p><span class="{val_class}">{val_label}</span> — {esc(v.get('validierung_begruendung'))}</p>
                        {nicht_belegt_html}
                    </div>
                    <div class="detail-section">
                        <h4>Beschreibung</h4>
                        <p>{beschreibung or '<em>Nicht angegeben</em>'}</p>
                    </div>
                    <div class="detail-section">
                        <h4>Relevante Quellen</h4>
                        <p>{quellen_html}</p>
                    </div>
                </div>
            </td>
        </tr>"""

    # Rejected section
    rejected_html = ""
    if rejected:
        rejected_html = '<h2 style="margin-top:30px;color:#721c24">Nicht verifizierte Ergebnisse</h2><ul class="rejected-list">'
        for v in rejected:
            rejected_html += f'<li><strong>{esc(v.get("name"))}</strong> ({esc(v.get("zugehoerige_kommune"))}) — {esc(v.get("validierung_begruendung"))}</li>'
        rejected_html += '</ul>'

    n_ja = sum(1 for v in accepted if v.get("validierung") == "ja")
    n_teil = sum(1 for v in accepted if v.get("validierung") == "teilweise")
    n_unp = sum(1 for v in accepted if v.get("validierung") == "nicht_pruefbar")

    html = f"""<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="utf-8">
<title>Klimaräte in Deutschland – Verifiziert</title>
<style>
    * {{ box-sizing: border-box; }}
    body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; margin: 20px; background: #f5f5f5; color: #333; }}
    h1 {{ color: #2d5016; margin-bottom: 8px; }}
    .subtitle {{ color: #666; margin-bottom: 20px; }}
    .summary {{ background: white; padding: 15px 20px; border-radius: 8px; margin-bottom: 20px; box-shadow: 0 1px 3px rgba(0,0,0,0.1); display: flex; gap: 24px; }}
    .stat {{ text-align: center; }}
    .stat-num {{ font-size: 28px; font-weight: 700; color: #2d5016; }}
    .stat-label {{ font-size: 12px; color: #666; }}
    input#search {{ width: 100%; padding: 10px 14px; margin-bottom: 15px; border: 1px solid #ccc; border-radius: 6px; font-size: 14px; }}
    table {{ border-collapse: collapse; width: 100%; background: white; border-radius: 8px; overflow: hidden; box-shadow: 0 1px 3px rgba(0,0,0,0.1); }}
    th {{ background: #2d5016; color: white; padding: 10px 8px; text-align: left; font-size: 13px; cursor: pointer; white-space: nowrap; }}
    th:hover {{ background: #3a6b1e; }}
    td {{ padding: 8px; border-bottom: 1px solid #eee; font-size: 13px; vertical-align: top; }}
    .row-main {{ cursor: pointer; }}
    .row-main:hover {{ background: #f0f7e8; }}
    .row-detail {{ display: none; background: #fafdf6; }}
    .row-detail.open {{ display: table-row; }}
    .detail-grid {{ display: grid; grid-template-columns: 1fr 2fr 1fr; gap: 20px; padding: 12px 8px; }}
    .detail-section h4 {{ margin: 0 0 6px 0; color: #2d5016; font-size: 13px; }}
    .detail-section p {{ margin: 0; font-size: 13px; line-height: 1.5; }}
    a {{ color: #2d5016; }}
    .status-aktiv {{ background: #d4edda; color: #155724; padding: 2px 8px; border-radius: 4px; font-size: 12px; }}
    .status-aufgeloest {{ background: #f8d7da; color: #721c24; padding: 2px 8px; border-radius: 4px; font-size: 12px; }}
    .status-unklar {{ background: #fff3cd; color: #856404; padding: 2px 8px; border-radius: 4px; font-size: 12px; }}
    .val-ja {{ background: #d4edda; color: #155724; padding: 2px 8px; border-radius: 4px; font-size: 12px; }}
    .val-teil {{ background: #fff3cd; color: #856404; padding: 2px 8px; border-radius: 4px; font-size: 12px; }}
    .val-unp {{ background: #e2e3e5; color: #383d41; padding: 2px 8px; border-radius: 4px; font-size: 12px; }}
    .hint {{ font-size: 12px; color: #999; margin-bottom: 10px; }}
    .unbacked {{ font-size: 12px; color: #856404; margin-top: 4px; padding-left: 18px; }}
    .unbacked li {{ margin-bottom: 2px; }}
    .rejected-list {{ font-size: 13px; }}
    .rejected-list li {{ margin-bottom: 6px; color: #721c24; }}
</style>
</head>
<body>
<h1>Klimaräte in Deutschland – Verifiziert</h1>
<p class="subtitle">Ergebnisse nach Quellenprüfung mit GPT-5-nano</p>
<div class="summary">
    <div class="stat"><div class="stat-num">{n_ja}</div><div class="stat-label">verifiziert</div></div>
    <div class="stat"><div class="stat-num">{n_teil}</div><div class="stat-label">teilweise</div></div>
    <div class="stat"><div class="stat-num">{n_unp}</div><div class="stat-label">nicht prüfbar</div></div>
    <div class="stat"><div class="stat-num">{len(rejected)}</div><div class="stat-label">abgelehnt</div></div>
</div>
<input type="text" id="search" placeholder="Suche..." onkeyup="filterTable()">
<p class="hint">Klicke auf eine Zeile für Details, Validierungsergebnis und Quellen.</p>
<table id="results">
<thead><tr>
    <th onclick="sortTable(0)">Name ↕</th>
    <th onclick="sortTable(1)">Kommune ↕</th>
    <th onclick="sortTable(2)">Bundesland ↕</th>
    <th onclick="sortTable(3)">Typ ↕</th>
    <th onclick="sortTable(4)">Status ↕</th>
    <th onclick="sortTable(5)">Validierung ↕</th>
    <th onclick="sortTable(6)">Klima-Mandat ↕</th>
    <th>Kontakt</th>
</tr></thead>
<tbody>{rows_html}</tbody>
</table>
{rejected_html}
<script>
function toggleDetail(id) {{
    document.getElementById(id).classList.toggle('open');
}}
function filterTable() {{
    const q = document.getElementById('search').value.toLowerCase();
    document.querySelectorAll('#results tbody tr.row-main').forEach(row => {{
        const detail = row.nextElementSibling;
        const match = row.textContent.toLowerCase().includes(q) ||
                      (detail && detail.textContent.toLowerCase().includes(q));
        row.style.display = match ? '' : 'none';
        if (detail) detail.style.display = match && detail.classList.contains('open') ? '' : 'none';
    }});
}}
function sortTable(col) {{
    const tbody = document.querySelector('#results tbody');
    const mainRows = Array.from(tbody.querySelectorAll('tr.row-main'));
    const asc = tbody.dataset.sortCol == col ? !(tbody.dataset.sortAsc === 'true') : true;
    mainRows.sort((a, b) => {{
        const av = a.cells[col].textContent.trim();
        const bv = b.cells[col].textContent.trim();
        return asc ? av.localeCompare(bv, 'de') : bv.localeCompare(av, 'de');
    }});
    mainRows.forEach(row => {{
        const detail = row.nextElementSibling;
        tbody.appendChild(row);
        if (detail && detail.classList.contains('row-detail')) tbody.appendChild(detail);
    }});
    tbody.dataset.sortCol = col;
    tbody.dataset.sortAsc = asc;
}}
</script>
</body>
</html>"""
    with open(path, "w", encoding="utf-8") as f:
        f.write(html)


def main():
    parser = argparse.ArgumentParser(description="Validate Klimarat search results")
    parser.add_argument("--test", action="store_true", help="Validate first 3 Gremien only")
    parser.add_argument("--input", default=str(RESULTS_DIR / "ergebnisse_raw.json"), help="Input JSON file")
    parser.add_argument("--clear-cache", action="store_true", help="Delete URL cache and re-fetch all")
    parser.add_argument("--debug", action="store_true", help="Save prompts and LLM responses to results/debug/")
    args = parser.parse_args()

    if args.clear_cache and URL_CACHE_FILE.exists():
        URL_CACHE_FILE.unlink()
        print("URL cache cleared.")

    # Load search results
    input_path = Path(args.input)
    if not input_path.exists():
        print(f"Error: {input_path} not found. Run main.py first.")
        return

    with open(input_path, encoding="utf-8") as f:
        search_results = json.load(f)

    gremien_count = sum(len(r.get("gefundene_gremien", [])) for r in search_results)
    print(f"Loaded {len(search_results)} search results with {gremien_count} Gremien")

    validated, fetched = asyncio.run(run_validation(search_results, test_mode=args.test, debug=args.debug))
    save_verified_results(validated, fetched)


if __name__ == "__main__":
    main()
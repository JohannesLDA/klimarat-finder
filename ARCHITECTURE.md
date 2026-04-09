# Klimarat-Finder – Architektur & Code-Dokumentation

## Überblick

Das Projekt durchsucht automatisiert deutsche Kommunen nach offiziellen Klimaräten, Klimabeiräten, Nachhaltigkeitsbeiräten und Bürgerräten Klima. Es nutzt die Perplexity Sonar API für die Webrecherche und GPT-4o-mini für die Quellenvalidierung.

### Pipeline

```
convert_destatis.py          gemeinden.py
        │                         │
        ▼                         │
  data/gemeinden.csv ◄────────────┘
        │
        ▼
     main.py  ◄──── api.py ◄──── prompt.py
        │                         config.py
        ▼
  results/ergebnisse_raw.json
  results/ergebnisse.csv
  results/ergebnisse.html
        │
        ▼
   validate.py  ◄──── fetcher.py
        │
        ▼
  results/verified/verifiziert_raw.json
  results/verified/verifiziert.csv
  results/verified/verifiziert.html
  results/url_cache.json
  results/debug/*.json (optional)
        │
        ▼
   make_map.py
        │
        ▼
  results/karte.html
  results/geocode_cache.json
```

---

## Dateien im Detail

### config.py – Zentrale Konfiguration

Lädt Umgebungsvariablen aus `.env` und definiert alle projektweiten Konstanten.

| Variable | Wert | Beschreibung |
|---|---|---|
| `PERPLEXITY_API_KEY` | aus `.env` | API-Key für Perplexity Sonar |
| `PERPLEXITY_MODEL` | `"sonar"` | Perplexity-Modell für Webrecherche |
| `PERPLEXITY_API_URL` | `https://api.perplexity.ai/chat/completions` | API-Endpunkt |
| `OPENAI_API_KEY` | aus `.env` | API-Key für OpenAI |
| `OPENAI_MODEL` | `"gpt-4o-mini"` | Modell für Validierung (gpt-5-nano ungeeignet: Reasoning-Modell) |
| `OPENAI_API_URL` | `https://api.openai.com/v1/chat/completions` | API-Endpunkt |
| `MIN_POPULATION` | `20_000` | Mindesteinwohnerzahl für Gemeindeauswahl |
| `MAX_CONCURRENCY` | `3` | Max. parallele API-Anfragen (gegen 429 Rate Limiting) |

**Dependencies:** `os`, `python-dotenv`

---

### prompt.py – KI-Prompt für die Suche

Definiert den System-Prompt und die Query-Generierung für die Perplexity Sonar API.

**`SYSTEM_PROMPT`** (Konstante)
Ausführliche Anweisungen auf Deutsch, die definieren:
- Was zählt: Offizielle Klimaräte, Klimabeiräte, Nachhaltigkeitsbeiräte, Bürgerräte Klima mit nachweisbarem Klimamandat
- Was nicht zählt: Bürgerinitiativen, einzelne Klimamanager, reine Umweltausschüsse, Naturschutzbeiräte ohne Klimamandat
- Qualitätsregeln: Im Zweifel lieber nicht melden, nur belegbare Informationen, keine inline-Referenzen
- Trennung: `klima_mandat` (1-2 Sätze) vs. `beschreibung` (alle Details)

**`build_query(gemeinde, bundesland, typ="Stadt") -> str`**
Erstellt die Suchanfrage pro Kommune. Fragt nach offiziellen Gremien, durchsucht Stadtwebsites, lokale Medien und Ratsinformationssysteme.

**Dependencies:** Keine

---

### api.py – Perplexity Sonar API-Client

Async HTTP-Client mit Retry-Logik und JSON-Schema-Validierung.

**`RESPONSE_SCHEMA`** (Konstante)
JSON-Schema, das die Struktur der API-Antwort erzwingt:
- `gefundene_gremien[]`: Array mit name, zugehoerige_kommune, typ, status (aktiv/aufgelöst/unklar), gruendungsjahr, klima_mandat, beschreibung, primaerquelle_url, kontakt_email/telefon/person
- `konfidenz`: hoch/mittel/niedrig
- `keine_ergebnisse_bemerkung`: Optionaler Text wenn nichts gefunden

**`MAX_RETRIES = 4`**, **`RETRY_BASE_DELAY = 10`**
Exponential Backoff: 10s → 20s → 40s → 80s bei HTTP 429.

**`async search_klimarat(client, gemeinde, bundesland, typ, semaphore) -> dict`**
Sendet eine Anfrage an Perplexity Sonar für eine einzelne Kommune. Nutzt `response_format: json_schema` für garantiert valides JSON. Temperatur 0.1, max 1500 Tokens. Citations kommen als Top-Level-Array (zuverlässige URLs aus dem Suchindex, nicht vom Modell generiert). Gibt bei Fehler einen Dict mit `error`-Feld zurück statt zu crashen.

**Dependencies:** `httpx`, `asyncio`, `json`, `config`, `prompt`

---

### gemeinden.py – Gemeinde-Daten laden

**`load_gemeinden(min_pop=None) -> pd.DataFrame`**
Lädt `data/gemeinden.csv`, filtert nach Mindesteinwohnerzahl, sortiert absteigend. Spalten: gemeinde, bundesland, einwohner, typ.

**`generate_gemeinden_csv()`**
Hilfsfunktion, die Anleitungen zur CSV-Erstellung druckt.

**Dependencies:** `pandas`, `pathlib`, `config`

---

### convert_destatis.py – Destatis-XLSX zu CSV

Konvertiert die offizielle Destatis-Datei `AuszugGV3QAktuell.xlsx` (Gemeindeverzeichnis) in `gemeinden.csv`.

**`LAND_CODES`** (Konstante)
Mapping der 2-stelligen Ländercodes auf Bundeslandnamen (01="Schleswig-Holstein" bis 16="Thüringen").

**`convert()`**
- Liest XLSX mit openpyxl (Satzart 60 = Gemeinde-Ebene)
- Extrahiert Name, Einwohner, Landcode
- Bereinigt Namen: entfernt Suffixe wie ", Stadt", ", Landeshauptstadt", ", Freie und Hansestadt"
- Bestimmt Typ (Stadt vs. Gemeinde)
- Filtert nach `MIN_POPULATION`
- Schreibt sortierte CSV

**Dependencies:** `openpyxl`, `csv`, `pathlib`, `config`

---

### fetcher.py – URL-Fetcher

Async HTTP-Fetcher für Webseiteninhalt-Extraktion.

**`SKIP_PATTERNS`**: Dateierweiterungen die übersprungen werden (.pdf, .xlsx, .doc, .zip, Bilder, …)

**`HEADERS`**: Browser-ähnlicher User-Agent für bessere Kompatibilität.

**`extract_text_from_html(html, max_chars=8000) -> str`**
Entfernt `<script>`, `<style>`, `<noscript>`, **`<nav>`**, **`<header>`**, **`<footer>`**, **`<aside>`** (Nav-Stripping!), dann alle HTML-Tags. Dekodiert HTML-Entities, komprimiert Whitespace, beschneidet auf max_chars.

**`async fetch_url(client, url, semaphore) -> dict`**
Fetcht eine URL mit Semaphore-Steuerung. Überspringt Binärdateien, prüft Content-Type, verwirft Seiten < 50 Zeichen. Rückgabe: `{url, status, content, reason}`.

**`async fetch_all_urls(urls, max_concurrent=10) -> dict[str, dict]`**
Fetcht alle URLs parallel (max 10 gleichzeitig), dedupliziert vorher. Rückgabe: Dict URL → Fetch-Ergebnis.

**Dependencies:** `asyncio`, `re`, `httpx`

---

### main.py – Hauptskript (Schritt 1: Suche)

Orchestriert die Suche über alle Gemeinden und erzeugt Ergebnis-Dateien.

**`clean_field(val) -> str`**
Bereinigt Feldwerte: None/NaN/"nan"/"null"/"unklar" → leerer String. Entfernt `[1][2]`-Zitationsmarker.

**`escape(val) -> str`**
clean_field + HTML-Escaping.

**`async run_search(df, max_concurrent) -> list[dict]`**
Parallele Suche über alle Gemeinden im DataFrame. Progress-Bar mit Live-Status (✓/✗/⚠).

**`build_klimarat_table(results) -> pd.DataFrame`**
Transformiert Ergebnisse von Gemeinde-zentrisch zu Gremium-zentrisch. Ein Row pro gefundenem Gremium (nicht pro durchsuchter Gemeinde). Gemeinden ohne Fund bekommen trotzdem einen Eintrag mit `name=None`.

**`save_results(results)`**
Speichert: ergebnisse_raw.json (Rohdaten), ergebnisse.csv (flache Tabelle), ergebnisse.html (interaktiv).

**`generate_html_table(df, path)`**
Interaktive HTML-Tabelle mit 8 Spalten, Click-to-Expand-Detailzeilen, Suchfeld, Spaltensortierung, farbcodierten Status-Badges (aktiv/aufgelöst/unklar), klickbaren Links und Kontaktdaten.

**`main()`**
CLI mit: `--test` (5 Teststädte), `--min-pop`, `--concurrency`, `--resume` (überspringt erfolgreiche Einträge aus vorherigem Lauf, wiederholt nur Fehler).

**Dependencies:** `asyncio`, `json`, `argparse`, `re`, `html`, `pandas`, `httpx`, `tqdm`, `pathlib`, `config`, `api`, `gemeinden`

---

### validate.py – Validierung (Schritt 2)

Prüft Suchergebnisse gegen tatsächliche Webinhalte.

**`VALIDATION_SYSTEM_PROMPT`** (Konstante)
Instruiert GPT-4o-mini als Faktenprüfer. Kategorien:
- `ja`: Kernaussagen (Existenz, Name, Kommune, Typ) belegt
- `teilweise`: Gremium existiert laut Quellen, Details nicht alle belegbar
- `nein`: Keine Quelle bestätigt Existenz

**`build_validation_prompt(gremium, fetched_sources) -> str`**
Baut den User-Prompt: Gremium-Infos + max. 5 Quellen (Primärquelle zuerst), je max. 6000 Zeichen.

**`save_debug(gremium, user_prompt, llm_response, fetched_sources)`**
Speichert Zwischenschritte in `results/debug/<name>.json`: gefetchter Content, Prompt, LLM-Antwort.

**`async validate_gremium(client, gremium, fetched_sources, semaphore, debug) -> dict`**
Validiert ein einzelnes Gremium. Gibt "nicht_pruefbar" zurück wenn keine Quellen erreichbar. Ruft GPT-4o-mini mit `response_format: json_object`. Extrahiert: verifiziert, begruendung, relevante_quellen, nicht_belegte_aussagen, korrigierte_beschreibung/mandat.

**`async run_validation(search_results, test_mode, debug)`**
Pipeline: URLs sammeln → URL-Cache prüfen → fehlende fetchen → Cache speichern → Gremien validieren. URL-Cache in `results/url_cache.json`.

**`save_verified_results(validated, fetched)`**
Filtert: `ja`/`teilweise`/`nicht_pruefbar` → akzeptiert, `nein`/`fehler` → abgelehnt. Speichert verifiziert_raw.json, verifiziert.csv, verifiziert.html.

**`generate_verified_html(accepted, rejected, path)`**
HTML mit Validierungs-Badges (grün/gelb/grau), "Nicht belegte Aussagen"-Listen, abgelehnte Ergebnisse am Ende.

**`main()`**
CLI: `--test` (3 Gremien), `--input`, `--clear-cache`, `--debug`.

**Dependencies:** `asyncio`, `json`, `argparse`, `re`, `httpx`, `tqdm`, `pandas`, `pathlib`, `config`, `fetcher`, `main`

---

### make_map.py – Kartenvisualisierung (Schritt 3)

Erzeugt interaktive Leaflet.js-Karte. Muss lokal ausgeführt werden (Geocoding via Nominatim).

**`geocode_gemeinden(names) -> dict`**
Geocodiert Gemeindenamen über Nominatim. Disk-Cache in `geocode_cache.json`. Rate-Limit: 1.1s pro Request. Bereinigt Suffixe vor der Suche.

**`COORDS_FALLBACK`** (Konstante)
Statische Koordinaten für 195 Großstädte als Fallback.

**`get_coords(name, geocoded) -> list | None`**
Lookup: zuerst Geocode-Cache, dann statisches Fallback.

**`build_map_data(df, geocoded) -> (markers_found, markers_none)`**
Gruppiert Gremien nach Gemeinde, erzeugt zwei Marker-Listen: mit Gremium (grün) und ohne (grau).

**`generate_html(markers_found, markers_none, path)`**
Leaflet-Karte mit: OpenStreetMap-Tiles, grüne Circle-Marker (Gremium gefunden), graue Circle-Marker (kein Fund), Suchfeld, Filter-Checkboxen, Popups mit Gremiendetails/Links/Kontakt, Tooltips, Statistik-Panel.

**Dependencies:** `json`, `time`, `pandas`, `pathlib`, `geopy`

---

## Datenmodell

### Suchergebnis (main.py → ergebnisse_raw.json)
```json
{
  "gemeinde": "Köln",
  "bundesland": "Nordrhein-Westfalen",
  "gefundene_gremien": [{
    "name": "Klimarat Köln",
    "zugehoerige_kommune": "Köln",
    "typ": "Klimarat",
    "status": "aktiv",
    "gruendungsjahr": "2020",
    "klima_mandat": "Beratendes Expertengremium für ...",
    "beschreibung": "Gegründet am 30. April 2020 ...",
    "primaerquelle_url": "https://...",
    "kontakt_email": null,
    "kontakt_person": "..."
  }],
  "konfidenz": "hoch",
  "citations": ["https://...", "https://..."]
}
```

### Validierungsergebnis (validate.py → verifiziert_raw.json)
Ergänzt jedes Gremium um:
```json
{
  "validierung": "ja | teilweise | nein | nicht_pruefbar | fehler",
  "validierung_begruendung": "...",
  "relevante_quellen": ["https://..."],
  "nicht_belegte_aussagen": ["..."],
  "korrigierte_beschreibung": "... oder null",
  "korrigiertes_mandat": "... oder null"
}
```

---

## CLI-Referenz

```bash
# Destatis-XLSX konvertieren
uv run convert_destatis.py

# Suche (Schritt 1)
uv run main.py                    # Alle Gemeinden
uv run main.py --test             # 5 Teststädte
uv run main.py --resume           # Nur fehlgeschlagene wiederholen
uv run main.py --min-pop 50000    # Custom Schwelle

# Validierung (Schritt 2)
uv run validate.py                # Alle Gremien validieren
uv run validate.py --test         # Erste 3 Gremien
uv run validate.py --debug        # Zwischenschritte speichern
uv run validate.py --clear-cache  # URL-Cache löschen und neu fetchen

# Karte (Schritt 3)
uv run make_map.py                # Geocodiert und erzeugt karte.html
```

---

## Dependencies (pyproject.toml)

| Paket | Zweck |
|---|---|
| httpx | Async HTTP-Client für API-Aufrufe und URL-Fetching |
| openai | OpenAI SDK (für Modell-Listing, nicht direkt in Pipeline) |
| openpyxl | Lesen der Destatis-XLSX-Datei |
| pandas | Datenverarbeitung, CSV-I/O |
| python-dotenv | Laden von `.env`-Variablen |
| tqdm | Fortschrittsbalken |
| geopy | Geocoding via Nominatim (für Karte) |

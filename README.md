# Klimarat-Finder

Automatisierte Suche nach offiziellen Klimaräten, Klimabeiräten, Nachhaltigkeitsbeiräten und Bürgerräten Klima in deutschen Kommunen.

Das Projekt durchsucht systematisch alle deutschen Gemeinden ab 20.000 Einwohnern (~706 Kommunen), verifiziert die Ergebnisse gegen Originalquellen und visualisiert sie als interaktive Karte.

## Ergebnisse

- **Interaktive Karte:** `results/karte.html`
- **Verifizierte Tabelle:** `results/verified/verifiziert.html`
- **Rohdaten:** `results/ergebnisse_raw.json`, `results/ergebnisse.csv`

## Wie es funktioniert

```
Destatis-Gemeindeverzeichnis
         │
         ▼
   [1] Suche (Perplexity Sonar)        ← Web-Recherche pro Kommune
         │
         ▼
   [2] Validierung (GPT-4o-mini)       ← Quellen fetchen & gegenchecken
         │
         ▼
   [3] Karte (Leaflet + Nominatim)     ← Geocoding & Visualisierung
```

**Schritt 1** nutzt die [Perplexity Sonar API](https://docs.perplexity.ai/) — ein LLM mit eingebautem Web-Zugriff. Für jede Kommune wird nach offiziellen Klimagremien gesucht. Die API liefert strukturierte Ergebnisse plus verifizierte Quell-URLs.

**Schritt 2** fetcht die Quell-Webseiten und lässt GPT-4o-mini prüfen, ob die Beschreibungen tatsächlich durch die Quellen belegt sind. Ergebnisse werden als "verifiziert", "teilweise verifiziert" oder "nicht verifiziert" kategorisiert.

**Schritt 3** geocodiert die Gemeinden via Nominatim und erzeugt eine interaktive Leaflet-Karte.

## Setup

### Voraussetzungen

- [uv](https://docs.astral.sh/uv/getting-started/installation/) (Python-Paketmanager)
- API-Keys für [Perplexity](https://perplexity.ai/) und [OpenAI](https://platform.openai.com/)
- Destatis-Gemeindeverzeichnis als XLSX ([Download](https://www.destatis.de/DE/Themen/Laender-Regionen/Regionales/Gemeindeverzeichnis/_inhalt.html))

### Installation

```bash
git clone https://github.com/DEIN_USERNAME/klimarat-finder.git
cd klimarat-finder

# .env anlegen
cp .env.example .env
# API-Keys in .env eintragen

# Destatis-XLSX nach data/ kopieren
cp ~/Downloads/AuszugGV3QAktuell.xlsx data/

# Dependencies installiert uv automatisch beim ersten Run
```

### Pipeline ausführen

```bash
# 1. Gemeindeliste aus Destatis-XLSX erzeugen
uv run convert_destatis.py

# 2. Suche starten (bei ~700 Gemeinden ca. 30-45 Min)
uv run main.py
uv run main.py --resume              # nach Abbruch fortsetzen

# 3. Ergebnisse validieren
uv run validate.py
uv run validate.py --debug           # Zwischenschritte speichern

# 4. Karte erzeugen (Geocoding beim ersten Lauf ~12 Min)
uv run make_map.py
```

## CLI-Optionen

| Befehl | Flag | Beschreibung |
|---|---|---|
| `main.py` | `--test` | Nur 5 Teststädte |
| | `--resume` | Fehlgeschlagene wiederholen |
| | `--min-pop N` | Mindesteinwohnerzahl |
| | `--concurrency N` | Max. parallele Requests |
| `validate.py` | `--test` | Nur 3 Gremien validieren |
| | `--debug` | Prompts/Antworten speichern |
| | `--clear-cache` | URL-Cache löschen |

## Was zählt als Klimarat?

Gesucht werden **offizielle, von der Kommune eingerichtete Gremien** mit nachweisbarem Klimamandat:

- Klimaräte, Klimabeiräte, Klimaschutzbeiräte
- Nachhaltigkeitsbeiräte (mit Klimamandat)
- Bürgerräte Klima

**Nicht** gesucht werden: Bürgerinitiativen, Klimamanager (Einzelpersonen), reguläre Umweltausschüsse ohne explizites Klimamandat, Naturschutzbeiräte ohne Klimabezug.

## Projektstruktur

```
klimarat-finder/
├── config.py              # API-Keys, Modelle, Schwellenwerte
├── prompt.py              # System-Prompt und Query-Builder
├── api.py                 # Perplexity Sonar Client mit Retry
├── gemeinden.py           # Gemeindeliste laden
├── convert_destatis.py    # Destatis-XLSX → gemeinden.csv
├── fetcher.py             # Async URL-Fetcher (HTML → Text)
├── main.py                # Schritt 1: Suche
├── validate.py            # Schritt 2: Quellenvalidierung
├── make_map.py            # Schritt 3: Leaflet-Karte
├── data/
│   ├── gemeinden.csv      # Generierte Gemeindeliste
│   └── AuszugGV3QAktuell.xlsx  # Destatis-Quelle (nicht im Repo)
└── results/               # Alle Outputs (nicht im Repo)
```

Detaillierte Code-Dokumentation: [ARCHITECTURE.md](ARCHITECTURE.md)

## Kosten

Grobe Schätzung für einen vollständigen Durchlauf (~706 Gemeinden):

| Schritt | API | Kosten |
|---|---|---|
| Suche | Perplexity Sonar | ~$3-5 |
| Validierung | GPT-4o-mini | ~$0.50 |
| Geocoding | Nominatim | kostenlos |

## Lizenz

MIT

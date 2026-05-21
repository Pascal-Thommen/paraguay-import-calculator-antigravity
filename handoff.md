# Paraguay Import-Kostenkalkulator v2.0 – Handoff-Dokument

## Projekt-Status

| Aspekt | Status |
|--------|--------|
| Basis-App | Antigravity-Version in `/home/pasc/antigravity-projects/paraguay-calc/` |
| Container-Engine | Podman (Rootless) |
| Meine Version läuft auf | Port 8501 (`localhost:127.0.0.1:8501`) |
| Antigravity-Version läuft auf | Port 8502 (`localhost:127.0.0.1:8502`) |
| Auto-Deploy | systemd User Service (`auto-deploy.service`) für Haupt-Repo |
| Haupt-Repo | `github.com/Pascal-Thommen/paraguay-import-calculator` |
| Antigravity-Repo | `github.com/Pascal-Thommen/paraguay-import-calculator-antigravity` |

## In der aktuellen Antigravity-App enthalten

- `app.py` (31KB) + `helpers.py` (37KB)
- **Mehrsprachigkeit** (de/en/es) via `t(key)`
- **HS-Code-Regelwerk** (SENACSA, SENAVE, DINAC, DINATRAN Warn-Icons)
- **State-Persistence** (JSON-Datei speichert Session-State)
- Refactored sauberer Code

## Entwicklungsplan v2.0 (noch NICHT umgesetzt)

### Phase 0: Datenbanken anlegen (als ERSTES)
1. `data/products_hs.db` – SQLite mit 200+ Seed-Daten (Paraguay-Importprodukte)
2. `data/currencies.json` – Währungen + API-Codes
3. `data/countries.json` – Herkunft → DAI-Default + Frachtsätze
4. Wechselkurs-API `open.er-api.com` testen

### Phase 1: Autocomplete-System
- `streamlit-searchbox` als Dependency
- Produktbeschreibung → Vorschläge aus SQLite → HS-Code schwarz
- Kein Treffer → Enter/Tab → KI-Vorschlag grau

### Phase 2: KI-Fallback
- Ollama Cloud API (`gemma3:4b` als Default)
- Token-sparsamer Prompt: nur 6 Ziffern Output
- Im Admin-Panel konfigurierbar

### Phase 3: Grau/Schwarz-Felder
- Systemwerte: `color: #888888` (grau)
- Nutzerwerte: `color: #1a1a1a` (schwarz)
- Tooltip zeigt ursprüngliche Schätzung

### Phase 4: Währungssystem
- Pro Produktzeile: Währungs-Dropdown
- Sidebar: Zone-Dropdown [Mercosur|Europa|USA|Asien|Sonstige]
- Live-Wechselkurse via API, überschreibbar
- Persistenz bei Reload

### Phase 5: Automatische Schätzungen (alle grau)
- Seefracht/kg, Luftfracht/kg, Versicherung (0.5% FOB), Valoración (0.5% CIF), DAI, IRE
- Zurücksetz-Button (🔄) neben jedem Feld

### Phase 6: Ergebnis-Tabelle
- Produkttabelle mit: Produkt | Menge | FOB | Kosten/Prod | Steuern | Gesamt
- Zusammenfassung: CIF + Steuern (grün für Gutschriften) + Gesamtimportwert
- Keine Spalte DAI in Produkttabelle

### Phase 7: Fehlerbehandlung
- Leere Zeilen → ignoriert, kein Crash
- FOB=0 → Hinweis, aber Berechnung läuft
- Ungültiger HS-Code → roter Rahmen, Regime=Standard
- API down → Fallback, kein Blocker

### Phase 8: Admin-Panel (nur lokal)
- URL: `http://127.0.0.1:8501/?admin=1`
- Blockiert bei externer IP
- Inhalte: Ollama Token, KI-Toggle, SQLite Analytics, Frachtsätze editierbar
- SQLite-Tabelle: `sessions` (anonymisiert)

### Phase 9: Tests + Podman-Deploy
- Unit-Tests erweitern
- Container auf Port 8501 deployen
- Auto-Deploy prüfen

## Wichtige Architektur-Entscheidungen

### Keine RUC-API existiert
- `turuc.com.py` hat keinen funktionierenden API-Endpoint
- Keine öffentliche REST-API für paraguayische RUCs verfügbar
- → IRE-Wizard bleibt manuell mit 3 Optionen: Standard (0.4%), Tourismus (1.0%), Gelegenheitsimporteur (4.0%)

### Europa-Abkommen
- EU-Mercosur FTA von 2019 noch NICHT ratifiziert (Stand 2025)
- Europa = Standard-WTO-Sätze, gleich wie Asien
- Zonen: Mercosur (0% DAI), Europa (14%), USA (10%), Asien (14%), Sonstige (16%)

### KI-Konfiguration
- **App-interne KI:** `gemma3:4b` (default, schnell, günstig)
- **Coding-Agent:** `qwen3-coder:480b` (Empfehlung für nächste Session)

## Recherche-Quellen
- Paraguay Zolltarif: NCM (Nomenclatura Común del Mercosur), HS-6 + 2 Mercosur-Ziffern
- Offizielle Quellen: `aduana.gov.py`, `senave.gov.py`, `set.gov.py`
- Wechselkurs-API: `https://open.er-api.com/v6/latest/USD` (kein API-Key)

## Dateien, die lokal existieren
- `/home/pasc/antigravity-projects/paraguay-calc/app.py`
- `/home/pasc/antigravity-projects/paraguay-calc/helpers.py`
- `/home/pasc/antigravity-projects/paraguay-calc/Dockerfile`
- `/home/pasc/antigravity-projects/paraguay-calc/requirements.txt`
- `/home/pasc/antigravity-projects/auto-deploy.sh`
- `/home/pasc/.config/systemd/user/auto-deploy.service`

## Was als Nächstes zu tun ist
1. Neue Session starten
2. Zu `/home/pasc/antigravity-projects/paraguay-calc/` navigieren
3. Phase 0 beginnen: Datenbanken anlegen (`data/products_hs.db`, `data/currencies.json`, `data/countries.json`)
4. Seed-Daten für 200+ Paraguay-Importprodukte einfügen
5. `streamlit-searchbox` in `requirements.txt` ergänzen
6. Wechselkurs-API testen (`open.er-api.com`)

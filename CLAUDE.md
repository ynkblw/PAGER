# PAGER – Hinweise für die Weiterentwicklung

## Hilfe-Skill immer mitpflegen (Pflicht)

PAGER liefert den Skill `pager-hilfe` mit (`src/pager/resources/skills/pager-hilfe/`). Er wird jeder
Agent-Sitzung (Workflow, Agent-Fenster, Chat) mitgegeben und beantwortet Nutzerfragen zu PAGER.

Jede neue oder geänderte Funktion, Einstellung, Seite, Schaltfläche oder Meldung wird **im selben
Zug** im Skill dokumentiert:

- passende Datei in `references/` (bedienung, workflows-erstellen, einstellungen, lessons-learned,
  technik, fehlerbehebung) ergänzen; neue Themen bekommen eine eigene Datei samt Zeile in der
  Tabelle von `SKILL.md`,
- neue Einträge der Seitenleiste in der Tabelle „Seitenleiste“ von `SKILL.md`,
- bei einem Versionssprung „Stand: PAGER <Version>“ in `SKILL.md` anheben.

`tests/test_help_skill.py` prüft das für Einstellungen, Seitenleiste, Übergabe-Modi, Fragetypen,
Freigabe-Regeln, Agent-Fenster-Optionen, Workflow-Schlüssel, MCP-Werkzeuge und die Version.

## Sonstiges

- Oberfläche und Texte auf Deutsch. Graue Erklärtexte kurz halten (eine Zeile); ausführliche
  Erklärungen hinter einen „?“-Knopf (`HelpButton`, `hint()`, `with_help()` in `ui/widgets/common.py`).
- KI-Anbindung nur über ACP (`pager/agent/`), keine Hersteller-SDKs.
- Tests: `QT_QPA_PLATFORM=offscreen uv run pytest -q`.

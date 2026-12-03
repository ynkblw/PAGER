# Technik

## Überblick

- Desktop-App in **Python 3.12** mit **PySide6 (Qt 6)**, für Windows und macOS. Fertige Programme
  (PyInstaller) unter GitHub Releases: Windows-ZIP (`PAGER\PAGER.exe`) bzw. Einzeldatei, macOS-ZIP
  (`PAGER.app`). Nicht signiert: Windows SmartScreen → „Weitere Informationen → Trotzdem ausführen“,
  macOS → „Systemeinstellungen → Datenschutz & Sicherheit → Dennoch öffnen“.
- Aus dem Quellcode: `uv sync && uv run pager`; Tests: `uv run pytest -q`.
- PAGER selbst sendet keine Daten ins Netz. Im Copilot-Chat-Modus übergibt der Nutzer den Prompt
  selbst, im ACP-Modus sendet der Agent die Daten an seinen Dienst. Es gelten die KI-Richtlinien der
  Organisation.

## Verbindung zum Agenten: Agent Client Protocol (ACP)

- ACP = JSON-RPC 2.0 über stdin/stdout des Agent-Prozesses. PAGER ist der Client (wie ein Editor).
- Ablauf: `initialize` → `session/new` (Arbeitsordner, MCP-Server) → beliebig oft `session/prompt`.
  Während einer Antwort: `session/update` (Text, Gedanken, Werkzeugaufrufe, Plan),
  `session/request_permission` (Freigaben), Rückfragen als Formular (`elicitation`), `session/cancel`.
- Agenten: **Claude Code** über den Adapter `claude-agent-acp` (npm `@agentclientprotocol/claude-agent-acp`,
  nutzt die installierte Claude Code CLI über `CLAUDE_CODE_EXECUTABLE`, Modell über `ANTHROPIC_MODEL`);
  **GitHub Copilot CLI** mit `copilot --acp` (GHE über `COPILOT_GH_HOST`); **eigener Agent** mit beliebigem Befehl.
- Ohne installierten Adapter startet PAGER ihn per `npx -y …` (erster Start dauert). Die gepackte
  macOS-App ergänzt den Suchpfad um die üblichen Ordner von node, npx, claude und copilot.
- PAGER bietet dem Agenten bewusst **keinen** Datei- oder Terminalzugriff über ACP an: Der Agent
  arbeitet mit eigenen Werkzeugen im Arbeitsordner, jede Freigabe läuft über PAGER.
- Rückfragen: Claude `AskUserQuestion`, Copilot `ask_user` → Formular in PAGER.
- Alle Agent-Fenster eines Laufs und der abschließende Auftrag nutzen eine Sitzung.
- Demo-Modus: simulierter Agent ohne KI (`/werkzeug` = Freigabe, `/frage` = Rückfrage).
- Rohdaten (Entwicklermodus): `RunHandle.raw_handler(richtung, text)` liefert alles, was über die
  Leitung geht (`out`, `in`, `stdout`, `stderr`). Der Lauf meldet sie je Agent (`main` bzw.
  `pdf:<datei>`) an `ui/widgets/cli_output.py`, das je Agent ein CLI-Fenster führt.

## Große PDFs, Modell je Workflow

- **Große PDFs** (`core/pdfsplit.py`): Ab mehr als 100 Seiten legt PAGER Seitenbereiche zu je 20 Seiten
  fest, extrahiert den Rohtext je Teil (`hilfsdateien/pdf-rohtext/`) und startet eine **eigene
  Agent-Sitzung** (eigener Kontext) mit dem Auftrag, genau diese Markdown-Dateien vollständig zu
  schreiben. Fehlende Teile ergänzt PAGER aus dem Rohtext. Der Haupt-Prompt verweist auf die Teile.
- **Modell je Workflow**: `Settings.with_model(workflow.model)` – Claude Code bekommt
  `ANTHROPIC_MODEL`, die Copilot CLI `--model`; zusätzlich setzt PAGER nach `session/new` die
  ACP-Konfigurationsoption `model` (`session/set_config_option`), wenn der Agent einen passenden Wert
  anbietet (Vergleich mit Wert oder Name).

## Was jede Agent-Sitzung bekommt

Bei jedem Lauf mit Agent (Workflow, Agent-Fenster, Chat) legt PAGER in den Arbeitsordner:
- `.claude/skills/<skill>/SKILL.md` – mitgelieferte Skills (`pager-hilfe`) und die aus dem
  Skill-Ordner; Claude Code und die Copilot CLI erkennen sie als Projekt-Skills.
- bei aktivem Lessons Learned: Skill `lessons-learned`, MCP-Server `lessons`.
- Hinweisdateien `.claude/CLAUDE.md` (Claude Code) und `.github/copilot-instructions.md` (Copilot) mit
  markierten Abschnitten (`<!-- name:start -->` … `<!-- name:end -->`), z. B. für Lessons und Chat.
- MCP-Server aus den Einstellungen plus `lessons` (Start: `PAGER --lessons-mcp`, in der
  Entwicklung `python -m pager.lessons.mcp_server`).

## Arbeitsordner und Ablage

| Was | Windows | macOS |
|---|---|---|
| Einstellungen (`settings.json`) | `%APPDATA%\PAGER\settings.json` | `~/Library/Application Support/PAGER/settings.json` |
| Eigene Workflows | `%APPDATA%\PAGER\workflows\*.yaml` | `~/Library/Application Support/PAGER/workflows/` |
| Verlauf (je Lauf ein Ordner) | `%LOCALAPPDATA%\PAGER\runs\` | `~/Library/Application Support/PAGER/runs/` |
| Chats (je Chat ein Ordner) | `%LOCALAPPDATA%\PAGER\chats\` | `~/Library/Application Support/PAGER/chats/` |
| Lessons Learned | `%LOCALAPPDATA%\PAGER\lessons.db` | `~/Library/Application Support/PAGER/lessons.db` |

Umgebungsvariablen `PAGER_CONFIG_DIR` / `PAGER_DATA_DIR` verlegen Einstellungs- bzw. Datenordner.

**Lauf-Ordner** (`runs/<Datum_Uhrzeit>_<workflow-id>/`): `AUFTRAG.md` (vollständiger Prompt),
`eingaben/<frage>/…` (Kopien der Unterlagen), `eingaben/_fest/` (feste Dateien des Workflows),
`eingaben/<frage>/<pdf>_teile/*.md` (zerlegte große PDFs), `ergebnisse/` (Dateien des Agenten), `hilfsdateien/`
(Skripte/Zwischenstände, nie angezeigt; u. a. `pdf-rohtext/` für große PDFs), `agent_<schritt>.md` (Verläufe der Agent-Fenster), das
Ergebnis (`ergebnis.md` bzw. `output_name`), bei „Nur Dateien“ `AGENT_ANTWORT.md`, `meta.json`
(Workflow, Antworten, Status, Backend). Ergebnis-Dateien werden nach dem Lauf in
`<Workflow>_<Datum>_ATLai.<endung>` umbenannt (`RunWorkspace.apply_result_names`).

**Chat-Ordner** (`chats/<Datum_Uhrzeit>/`): `anhaenge/` (angehängte Dateien), `ergebnisse/` (vom Agenten
erstellte Dateien), `chat.json` (Verlauf für die App: Titel, Zeiten, Nachrichten), `chat.md` (Verlauf
zum Lesen), `.claude/`, `.github/` (Skills, Hinweise).

## Aufbau des Codes (`src/pager/`)

| Ordner | Inhalt |
|---|---|
| `app.py`, `__main__.py`, `config.py` | Einstieg (auch `--lessons-mcp`), Einstellungen, Pfade |
| `core/` | UI-unabhängige Logik: Workflow-Modell (`workflow.py`), Editor-Logik (`authoring.py`), Prompt (`prompting.py`), Text aus Dateien (`extract.py`), große PDFs zerlegen (`pdfsplit.py`), Arbeitsordner (`workspace.py`), Skills (`skills.py`), Chat (`chat.py`), Hinweisdateien (`instructions.py`) |
| `agent/` | ACP-Client (`acp.py`), Sitzungen, Ereignisse, Agent-Profile (`profiles.py`), Demo-Agent |
| `copilot/` | Backends für den abschließenden Auftrag: ACP, Copilot CLI (alt), Demo |
| `lessons/` | Lessons Learned: Datenbank (`store.py`), MCP-Server (`mcp_server.py`), Einbindung (`provision.py`) |
| `resources/` | Logo, App-Icon, mitgelieferte Workflows (`workflows/`) und Skills (`skills/`) |
| `ui/` | Oberfläche: `pages/` (Start, Chat, Assistent, Übergabe, Lauf, Verlauf, Lessons, Einstellungen, Editor), `widgets/` (u. a. Einführung `intro.py`, Einrichtungsassistent `setup_assistant.py`), Theme, Animationen |

Entwickleroptionen kennzeichnen: `devmode.mark(widget)` (Eigenschaft `dev`) – das Stylesheet färbt sie
lila (`C["dev"]` in `ui/theme.py`). Lila ist dem Entwicklermodus vorbehalten.

Erweitern: neuer Fragetyp → `QuestionType` (`core/workflow.py`), Widget in `ui/widgets/fields.py`,
Eintrag in `QUESTION_TYPES` (`core/authoring.py`). Neues Backend → `copilot.base.Backend`. Weiterer
ACP-Agent → Profil in `agent/profiles.py`.

## Build und Release

- Lokal: `uv run python scripts/build.py --package` (macOS: `dist/PAGER.app`) bzw.
  `--onefile --package` (Windows). Ergebnis in `release/`.
- Ein Git-Tag `v*` startet den Release-Workflow (Build auf Windows und macOS, Tests, Release).
  Vorher Version in `pyproject.toml` und `src/pager/__init__.py` anheben.

## Hilfe-Skill pflegen

Dieser Skill liegt in `src/pager/resources/skills/pager-hilfe/` und wird bei jedem Agent-Lauf und
Chat mitgegeben. Regel für die Weiterentwicklung: **Jede neue oder geänderte Funktion, Einstellung,
Seite oder Schaltfläche wird im selben Zug hier dokumentiert** (passende Datei in `references/`,
bei neuen Seiten auch die Tabelle in `SKILL.md`, und „Stand: PAGER <Version>“ aktualisieren).
Der Test `tests/test_help_skill.py` prüft, dass Einstellungen, Seitenleiste, Übergabe-Modi,
Fragetypen, Freigabe-Regeln, Agent-Fenster-Optionen und MCP-Werkzeuge erwähnt sind und die Version
stimmt.

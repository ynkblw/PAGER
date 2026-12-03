# Einstellungen

Seitenleiste → **Einstellungen**. Änderungen gelten nach **Speichern** (unten rechts); Ausnahmen:
Entwicklermodus und Skill-Ordner gelten sofort. Die Einstellungen liegen nur lokal in `settings.json`
(Pfad siehe `technik.md`).

## PAGER einrichten (Einführung und Einrichtungsassistent)

Der Kasten oben hat zwei Knöpfe:
- **Einführung starten** (nach Abschluss „Einführung wiederholen“) – Einführung im Apple-Stil: erklärt
  PAGER, richtet die Verbindung ein (bestehende behalten, KI-Agent über den Einrichtungsassistenten oder
  Demo-Modus), lässt einen ersten Workflow wählen und begleitet dessen Durchlauf mit Hinweisen oben auf
  jeder Seite. Details in `bedienung.md` → „Einführung“.
- **Nur Verbindung einrichten** (bzw. „Verbindung erneut einrichten …“) – der Einrichtungsassistent:
1. **Willkommen**.
2. **KI-Agent wählen** – Claude Code oder GitHub Copilot CLI. Nur im Entwicklermodus sichtbar; sonst
   wird die GitHub Copilot CLI eingerichtet.
3. **GitHub-Enterprise-Adresse** – leer lassen bei github.com.
4. **Automatischer Test** – prüft Installation und Anmeldung und öffnet testweise eine Sitzung.
   „Alles bereit“ → **Fertig**; sonst Hinweise, **Erneut testen** oder **Trotzdem übernehmen**.
Der Assistent setzt die Übergabe auf „KI-Agent über ACP“. Weitere Optionen nur in den Einstellungen.

## Workflows

Liste aller Workflows mit **＋ Neuer Workflow**, **✎ Bearbeiten**, **⧉ Duplizieren**, **Importieren …**,
**📂 Ordner öffnen**, **Löschen** (siehe `workflows-erstellen.md`).

## Verbindung zur KI

### Übergabe (Modus)

| Modus (`backend`) | Ablauf | Voraussetzung |
|---|---|---|
| Copilot Chat (`chat`) – Standard | Prompt in die Zwischenablage, Chat öffnet sich, Antwort zurück in PAGER einfügen | Zugriff auf Copilot Chat |
| KI-Agent über ACP (`acp`) | PAGER spricht direkt mit dem Agenten: Antwort live, Agent-Fenster, Chat, Freigaben, Ergebnis-Dateien, Lessons Learned | Claude Code oder GitHub Copilot CLI |
| Copilot CLI – Einzelaufruf (`copilot-cli`, alt) | `copilot -p …` im Arbeitsordner, ohne Rückfragen und Agent-Fenster | GitHub Copilot CLI |
| Demo-Modus (`demo`) | Antworten und Agent-Fenster werden simuliert, keine KI | – |

| Feld | Bedeutung |
|---|---|
| GHE-Adresse | eure GitHub-Enterprise-Instanz, z. B. `https://<instanz>.ghe.com`; leer = github.com |
| Copilot Chat | Seite, die nach dem Kopieren des Prompts geöffnet wird; leer = `<GHE-Adresse>/copilot`; **↗ Öffnen** testet sie |

Nur bei „Copilot CLI – Einzelaufruf“: **Programm** (leer = `copilot` im PATH suchen), **Modell**,
**Parameter** (z. B. `--deny-tool=shell`), **Zeitlimit** (nur im Entwicklermodus), **Verbindung testen**,
**Bei Copilot anmelden …**.

### KI-Agent über ACP

| Feld | Bedeutung |
|---|---|
| Agent | Claude Code, GitHub Copilot CLI oder Eigener ACP-Agent („?“ erklärt die Unterschiede) |
| Einrichtung prüfen | Prüfliste: CLI und Version, Node.js, ACP-Adapter, Anmeldung – mit Knöpfen **Installieren …**, **Anmelden …** (öffnen ein Terminal), **↻ Erneut prüfen** |
| 🔌 Verbindung testen (ACP) | startet den Agenten, öffnet eine Sitzung und beendet sie wieder – ohne Nachricht an die KI; zeigt Agent, Version, Modi, Modelle |
| Claude Code CLI | Pfad zu `claude` (leer = automatisch); Haken „Diese Claude Code CLI für den Adapter verwenden (empfohlen)“ |
| ACP-Adapter | Startbefehl des Adapters, leer = `claude-agent-acp` oder `npx -y @agentclientprotocol/claude-agent-acp` |
| Copilot CLI | Pfad zu `copilot` (leer = automatisch); wird mit `--acp` gestartet |
| Startbefehl | nur bei „Eigener ACP-Agent“ |
| Modell | leer = Standard des Agenten; auch im Agent-Fenster umschaltbar. Ein Workflow kann ein eigenes festes Modell haben (Editor → Allgemein → KI-Modell), das dann Vorrang hat |
| Freigaben | nur im Entwicklermodus sichtbar, siehe unten |
| Parameter | zusätzliche Startparameter, z. B. `--add-dir=C:\Projekte` |
| Zeitlimit | maximale Laufzeit eines Workflows (Minuten; gilt für den abschließenden Auftrag und das Zerlegen großer PDFs). **Nur im Entwicklermodus sichtbar** |
| MCP-Server | zusätzliche Werkzeuge für den Agenten (Name, Befehl, Argumente; stdio), z. B. später der TIA-MCP-Server. Der Server „lessons“ ist automatisch dabei |

**Freigaben** (`permission_policy`) für Werkzeugaufrufe des Agenten:

| Regel | Verhalten |
|---|---|
| Alles erlauben (`allow`, Standard) | keine Rückfragen, der Agent arbeitet selbstständig |
| Jedes Mal nachfragen (`ask`) | jede Anfrage erscheint in PAGER mit den Optionen des Agenten |
| Lesen automatisch erlauben (`read`) | Lesen, Suchen, Nachdenken ohne Rückfrage, sonst nachfragen |
| Alle Werkzeuge ablehnen (`deny`) | nur Textantworten, **keine Dateien** |

## Skills

Eigener Skill-Ordner (Feld **Skill-Ordner** mit „…“). PAGER sucht darin und in allen Unterordnern
nach Skills (je Skill ein Ordner mit `SKILL.md`, oder eine `.md`-Datei mit YAML-Kopf `name`/`description`)
und gibt sie dem Agenten bei jedem Lauf und im Chat mit. Die Liste zeigt gefundene Skills; mitgelieferte
Skills (📘 „mitgeliefert“, z. B. `pager-hilfe`) sind immer dabei. **↻ Neu einlesen**, **📂 Ordner öffnen**.
Bei gleichem Ordnernamen gilt der mitgelieferte bzw. zuerst gefundene Skill.

## Lessons Learned

Schalter: Der Agent ruft passende Lessons ab und meldet Korrekturen als Entwurf. Gilt für „KI-Agent
über ACP“ ab der nächsten Sitzung (Details: `lessons-learned.md`).

## Ablage

| Feld | Bedeutung |
|---|---|
| Geteilte Ordner | weitere Workflow-Ordner, z. B. ein Team-Laufwerk (`\\server\freigabe\PAGER`), einer pro Zeile |
| Verlauf | Ordner für alle Läufe (leer = Standard im Benutzerprofil) |
| Beispiele | mitgelieferte Beispiel-Workflows anzeigen |

## Entwicklermodus

Schalter, gilt sofort. Blendet ein: Protokoll bei jedem Vorgang (mit Kopieren), Prompt-Vorschau vor
dem Start und bei der Übergabe, ACP-Rohdaten im Agent-Fenster, den Knopf **>_ CLI** (rohe Ausgabe der
arbeitenden Agenten, je Agent ein eigenes Fenster – siehe `bedienung.md`), Auswahl der Freigaben, Wahl
des KI-Agenten im Einrichtungsassistenten, das **Zeitlimit** (maximale Laufzeit eines Workflows). Die
Seitenleiste zeigt dann „ENTWICKLERMODUS“.

**Erkennungsfarbe Lila:** Der Schalter selbst, die Karte „Entwicklermodus“, das Abzeichen in der
Seitenleiste und alle Entwickleroptionen im ganzen Programm (Beschriftung und Rahmen von Freigaben und
Zeitlimit, Prompt-Vorschau, Rohdaten, Protokoll, CLI-Knopf und CLI-Fenster, Agent-Wahl im
Einrichtungsassistenten) sind lila. Was lila ist, sehen normale Nutzer nicht.

## settings.json – alle Schlüssel

| Schlüssel | Bedeutung | Standard |
|---|---|---|
| `backend` | Übergabe-Modus: `chat`, `acp`, `copilot-cli`, `demo` | `chat` |
| `ghe_host` | GHE-Adresse | leer = github.com |
| `chat_url` | Adresse von Copilot Chat | leer = `<ghe_host>/copilot` |
| `copilot_path` | Copilot CLI (Einzelaufruf und ACP) | leer = automatisch |
| `model` | Modell für den Copilot-CLI-Einzelaufruf | leer |
| `agent` | `claude-code`, `copilot`, `custom` | `claude-code` |
| `claude_path` | Pfad zur Claude Code CLI | leer = automatisch |
| `use_installed_claude` | Adapter nutzt die installierte Claude Code CLI | `true` |
| `acp_adapter` | Startbefehl des Claude-Code-ACP-Adapters | leer = automatisch |
| `agent_command` | Startbefehl eines eigenen ACP-Agenten | leer |
| `agent_args` | zusätzliche Parameter für den Agenten | leer |
| `agent_model` | Modell des Agenten | leer |
| `permission_policy` | `allow`, `ask`, `read`, `deny` | `allow` |
| `mcp_servers` | Liste `{name, command, args}` | leer |
| `skills_dir` | eigener Skill-Ordner | leer |
| `lessons_enabled` | Lessons Learned einbinden | `true` |
| `show_examples` | Beispiel-Workflows anzeigen | `true` |
| `workflow_dirs` | geteilte Workflow-Ordner | leer |
| `developer_mode` | Entwicklermodus | `false` |
| `setup_done` | Einrichtungsassistent abgeschlossen | `false` |
| `intro_done` | Einführung (inkl. erstem Workflow-Durchlauf) abgeschlossen; Knopf heißt dann „Einführung wiederholen“ | `false` |
| `schema` | Version des Einstellungsformats (intern) | `2` |
| `cli_extra_args` | Parameter für den Copilot-CLI-Einzelaufruf | leer |
| `timeout_minutes` | Zeitlimit: maximale Laufzeit eines Workflows (nur im Entwicklermodus einstellbar) | `30` |
| `runs_dir` | Verlauf-Ordner | leer = Standard |

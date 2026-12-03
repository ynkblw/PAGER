---
name: pager-hilfe
description: Vollständiges Handbuch zur Desktop-App PAGER (Bedienung und Technik). Nutze diesen Skill bei
  JEDER Frage zu PAGER - z. B. wie man Workflows startet oder anlegt, was eine Einstellung bewirkt, wie
  Chat, Agent-Fenster, Verlauf, Lessons Learned, Skills, MCP-Server oder die Verbindung zu Claude Code /
  GitHub Copilot funktionieren, wo Daten liegen und was bei Fehlermeldungen zu tun ist.
---

# PAGER-Hilfe

Stand: PAGER 0.6.1

Du beantwortest Fragen zu **PAGER**, der Desktop-App, in der du gerade läufst. Antworte auf Deutsch,
konkret und in der Sprache der Oberfläche (Menüpfade wie **Einstellungen → Verbindung zur KI → Übergabe**,
Beschriftungen exakt wie in der App). Erfinde keine Funktionen: Was hier und in `references/` nicht
steht, gibt es (noch) nicht – sag das ehrlich und nenne, falls passend, den nächstbesten Weg.

## So gehst du vor

1. Ordne die Frage einem Thema zu und lies die passende Datei in `references/` (bei Bedarf mehrere).
2. Antworte mit dem kürzesten Weg zum Ziel: nummerierte Klickschritte, danach – nur wenn hilfreich –
   ein, zwei Sätze Hintergrund.
3. Bei Fehlermeldungen zuerst `references/fehlerbehebung.md` lesen.
4. Technische Fragen (Dateien, Protokolle, Code) beantwortest du mit `references/technik.md`.

| Thema | Datei |
|---|---|
| Seiten der App, Workflow ausführen, Einführung, Chat und Chat-Verlauf, Verlauf, Ergebnisse und ihre Dateinamen, große PDFs, Fenstergröße | `references/bedienung.md` |
| Workflows anlegen und bearbeiten (Editor, Fragen, Bedingungen, Prompt-Vorlage, Agent-Fenster, KI-Modell, feste Dateien, YAML) | `references/workflows-erstellen.md` |
| Alle Einstellungen, Einführung, Einrichtungsassistent, Entwicklermodus, `settings.json` | `references/einstellungen.md` |
| Lessons Learned (Bibliothek, Posteingang, Editor, MCP-Server) | `references/lessons-learned.md` |
| Technik: Architektur, ACP, MCP, Skills, Arbeitsordner, Ablage, Entwicklung | `references/technik.md` |
| Fehlermeldungen, häufige Fragen | `references/fehlerbehebung.md` |

## PAGER in einem Absatz

PAGER führt Schritt für Schritt durch alle Angaben, die für eine gute KI-Antwort nötig sind
(**Workflows**), und baut daraus einen fertigen Auftrag (Prompt). Hochgeladene Dateien werden
eingebettet. Der Auftrag geht entweder per Zwischenablage an **Copilot Chat** oder über das
**Agent Client Protocol (ACP)** direkt an einen **KI-Agenten** (Claude Code, GitHub Copilot CLI).
Außerdem gibt es einen freien **Chat** mit dem Agenten, einen **Verlauf** aller Läufe und die
Bibliothek **Lessons Learned**, aus der der Agent lernt, was er früher falsch verstanden hat.

## Seitenleiste

Oben Start, Verlauf und Lessons Learned, unten Chat und Einstellungen.

| Eintrag | Wozu |
|---|---|
| **Start** | Workflow-Kacheln, nach Kategorien gruppiert. Klick startet, Rechtsklick → Starten / Bearbeiten |
| **Verlauf** | Alle bisherigen Läufe; Doppelklick öffnet das Ergebnis |
| **Lessons Learned** | Korrekturen am Agenten: Bibliothek, Posteingang für Entwürfe, Archiv, Editor. Rote Zahl = offene Entwürfe |
| **Chat** | Freier Chat mit dem KI-Agenten inkl. Anhängen, Rückfragen und Chat-Verlauf (☰: frühere Chats öffnen, durchsuchen, fortsetzen, löschen); braucht „KI-Agent über ACP“ oder Demo |
| **Einstellungen** | Einführung und Einrichtung, Workflows verwalten, Verbindung zur KI, Skills, Lessons Learned, Ablage, Entwicklermodus |

Unten in der Seitenleiste zeigt ein Kasten den Verbindungsstatus (z. B. „Claude Code · ACP“) und im
Entwicklermodus das lila Abzeichen „ENTWICKLERMODUS“ (Lila kennzeichnet überall Entwickleroptionen). Bei schmalem Fenster ist die Seitenleiste kompakt:
nur Symbole (Name als Tooltip), der Status als farbiger Punkt.

## Wichtige Grundbegriffe

- **Workflow** – Fragebogen + Prompt-Vorlage. Besteht aus **Schritten** (Seiten mit Fragen) und
  optional **Agent-Fenstern** (Schritte, in denen man direkt mit dem Agenten schreibt).
- **Übergabe-Modus** – wie der Auftrag zur KI kommt: Copilot Chat, KI-Agent über ACP, Copilot CLI (alt), Demo.
- **Lauf** – eine Ausführung eines Workflows mit eigenem Arbeitsordner (Prompt, Unterlagen, Ergebnisse).
- **Skill** – Zusatzwissen für den Agenten (Ordner mit `SKILL.md`). Dieser Skill ist mitgeliefert.
- **Lesson** – Regel „Wenn … dann richtig … nicht … weil …“, die der Agent vor seiner Arbeit abruft.
- **„?“-Knopf** – neben kurzen Erklärungen in der App; ein Klick zeigt die ausführliche Fassung.

## Pflege dieses Skills

Dieser Skill wird mit PAGER ausgeliefert (`src/pager/resources/skills/pager-hilfe/`) und bei jedem
Agent-Lauf und Chat in den Arbeitsordner kopiert. Jede neue oder geänderte Funktion von PAGER muss
hier nachgetragen werden (siehe `references/technik.md` → „Hilfe-Skill pflegen“).

<div align="center">

<img src="src/pager/resources/atlas-ai-pager.png" width="260" alt="PAGER – Atlas AI">

# PAGER

**Geführte Prompts und KI-Agenten – ohne Prompt-Engineering-Kenntnisse.**

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![PySide6](https://img.shields.io/badge/UI-PySide6%20(Qt%206)-41CD52?logo=qt&logoColor=white)
![Plattform](https://img.shields.io/badge/Plattform-Windows%20%7C%20macOS-0078D4)
![Version](https://img.shields.io/badge/Version-0.5-orange)
![Tests](https://img.shields.io/badge/Tests-pytest-0A9EDC?logo=pytest&logoColor=white)

</div>

PAGER fragt Schritt für Schritt alle Angaben ab, die für eine gute KI-Antwort nötig sind, und baut
daraus einen fertigen Prompt. Hochgeladene Dateien werden eingebettet. Der Prompt geht per
Zwischenablage an **Copilot Chat** oder über das **Agent Client Protocol (ACP)** direkt an einen
**KI-Agenten** (heute Claude Code, später die GitHub Copilot CLI). Ergebnisse landen im Verlauf, als
Text (PDF/Markdown-Export) oder als Dateien, die der Agent erstellt hat.

| Ohne PAGER | Mit PAGER |
|---|---|
| Prompt aus dem Wiki kopieren, Platzhalter selbst ersetzen | Fragebogen mit Pflichtfeldern, Auswahllisten und Prüfung |
| Excel/PDF von Hand in den Chat kopieren | Dateien per Drag & Drop, Inhalt wird eingebettet |
| Jeder formuliert anders | Eine Vorlage für das ganze Team |
| Antworten verschwinden im Chat | Verlauf mit Angaben, Prompt, Antwort und Dateien |

<details>
<summary><b>Screenshots</b></summary>

| Startseite | Workflow | Übergabe an Copilot Chat | Ergebnis |
|---|---|---|---|
| <img src="docs/01-startseite.png" alt="Startseite"> | <img src="docs/02-workflow.png" alt="Workflow"> | <img src="docs/03-uebergabe.png" alt="Übergabe"> | <img src="docs/04-ergebnis.png" alt="Ergebnis"> |
| **Editor: Frage** | **Editor: Bedingung** | **Editor: Prompt-Vorlage** | **Einstellungen** |
| <img src="docs/05-editor-frage.png" alt="Editor Frage"> | <img src="docs/06-editor-bedingung.png" alt="Editor Bedingung"> | <img src="docs/07-editor-prompt.png" alt="Editor Prompt"> | <img src="docs/08-einstellungen.png" alt="Einstellungen"> |
</details>

**Inhalt:** [Installation](#installation) · [Einrichtung](#einrichtung) ·
[Workflows erstellen](#workflows-erstellen) · [Agent-Fenster](#agent-fenster) · [Chat](#chat) ·
[Daten & Ablage](#daten--ablage) · [Entwicklung](#entwicklung) · [FAQ](#faq)

## Installation

Fertige Programme gibt es unter [Releases](https://github.com/ynkblw/PAGER/releases/latest). Keine
Installation und keine Administratorrechte nötig.

| System | Datei | Start |
|---|---|---|
| Windows 10/11 | `PAGER-<version>-windows.zip` *(empfohlen)* | entpacken, `PAGER\PAGER.exe` starten |
| Windows 10/11 | `PAGER-<version>-windows.exe` | einzelne Datei, startet etwas langsamer |
| macOS 12+ (Apple Silicon) | `PAGER-<version>-macos.zip` | entpacken, `PAGER.app` nach *Programme* ziehen |

Die Programme sind nicht signiert. **Windows:** SmartScreen → *Weitere Informationen → Trotzdem
ausführen*. **macOS:** *Systemeinstellungen → Datenschutz & Sicherheit → Dennoch öffnen*.

Aus dem Quellcode (benötigt [uv](https://docs.astral.sh/uv/), Python 3.12 wird bei Bedarf geladen):

```bash
git clone <repo-url> PAGER && cd PAGER
uv sync && uv run pager
```

## Einrichtung

Alles Weitere geschieht in PAGER unter **Einstellungen**. Die Einstellungen werden nur lokal
gespeichert (siehe [Daten & Ablage](#daten--ablage)).

### Schnellstart: Einführung

**Einstellungen → PAGER einrichten → Einführung starten** erklärt PAGER im Stil der macOS-Einrichtung,
richtet die Verbindung ein (bestehende behalten, KI-Agent über den Einrichtungsassistenten oder
Demo-Modus), lässt einen ersten Workflow wählen und begleitet dessen Durchlauf: Ein Hinweis oben auf
jeder Seite erklärt den nächsten Schritt (Fragen beantworten → prüfen & starten → Agent arbeitet →
Ergebnis). Danach heißt der Knopf „Einführung wiederholen“.

### Einrichtungsassistent

**Einstellungen → PAGER einrichten → Nur Verbindung einrichten** führt in wenigen Schritten zur fertigen
Verbindung über ACP:

1. **KI-Agent wählen** – Claude Code oder GitHub Copilot CLI (nur im Entwicklermodus; sonst wird die
   GitHub Copilot CLI eingerichtet).
2. **GHE-Adresse** eingeben (leer = github.com).
3. **Automatischer Test:** PAGER prüft Installation und Anmeldung und öffnet testweise eine Sitzung.

Fehlt noch etwas (Installation, Anmeldung), helfen die Knöpfe unter *Verbindung zur KI*. Alle
weiteren Optionen stehen in den Einstellungen, nicht im Assistenten.

### Entwicklermodus

**Einstellungen → Entwicklermodus** (Schalter, gilt sofort). Blendet ein:

- ein **Protokoll** bei jedem Vorgang (Lauf, Übergabe an Copilot Chat): Prompt-Größe, Anhänge,
  Verbindung, Arbeitsschritte und Freigaben des Agenten, Dauer – mit **Kopieren**,
- die **Prompt-Vorschau** vor dem Start und bei der Übergabe,
- die **ACP-Rohdaten** im Agent-Fenster,
- die Auswahl der **Freigaben** und im Assistenten die Wahl des KI-Agenten,
- das **Zeitlimit** (maximale Laufzeit eines Workflows).

### 1. Übergabe-Modus wählen

**Einstellungen → Verbindung zur KI → Übergabe**

| Modus | Ablauf | Voraussetzung |
|---|---|---|
| **Copilot Chat** *(Standard)* | Prompt in die Zwischenablage, Chat öffnet sich, Antwort zurück in PAGER einfügen | Zugriff auf Copilot Chat |
| **KI-Agent über ACP** | PAGER spricht direkt mit dem Agenten: Antwort live, Agent-Fenster, Freigaben, Ergebnis-Dateien | Claude Code **oder** GitHub Copilot CLI |
| **Copilot CLI – Einzelaufruf** *(alt)* | `copilot -p …` im Arbeitsordner, ohne Rückfragen | GitHub Copilot CLI |
| **Demo** | Antworten und Agent-Fenster werden simuliert | – |

> **Zum Ausprobieren:** Modus **Demo** wählen und den mitgelieferten Workflow
> **„Agent-Direktkontakt (Test)“** starten. Dort simuliert `/werkzeug` eine Freigabe, `/frage`
> eine Rückfrage.

### 2a. Copilot Chat

| Feld | Bedeutung | Beispiel |
|---|---|---|
| GHE-Adresse | eure GitHub-Enterprise-Instanz, leer = github.com | `https://<instanz>.ghe.com` |
| Copilot Chat | Seite, die nach dem Kopieren geöffnet wird, leer = `<GHE-Adresse>/copilot` | – |

Mehr ist nicht nötig: keine Custom Agents, keine Copilot CLI, keine Admin-Rechte.

### 2b. KI-Agent über ACP

**Voraussetzungen installieren** (einmalig, im Terminal):

| Agent | Installation | Anmeldung |
|---|---|---|
| **Claude Code** *(aktuell)* | [Claude Code](https://docs.anthropic.com/en/docs/claude-code/setup) und [Node.js](https://nodejs.org/), dann `npm install -g @agentclientprotocol/claude-agent-acp` | `claude auth login` |
| **GitHub Copilot CLI** *(geplant)* | `npm install -g @github/copilot` (oder `winget install GitHub.Copilot`) | `copilot login --host <GHE-Adresse>` |
| **Eigener Agent** | beliebiger Befehl, der ACP über stdio spricht | – |

Ohne installierten Adapter startet PAGER ihn über `npx -y @agentclientprotocol/claude-agent-acp`
(erster Start dauert länger). Die macOS-App ergänzt beim Start selbst den Suchpfad um die üblichen
Ordner von node, npx, claude und copilot.

**In PAGER einrichten** (Übergabe: „KI-Agent über ACP“):

1. **Agent wählen:** Claude Code, GitHub Copilot CLI oder eigener Agent.
2. **Einrichtung prüfen:** PAGER prüft CLI, Version, Adapter und Anmeldung und zeigt, was fehlt.
   **Installieren …** und **Anmelden …** öffnen ein Terminal mit dem passenden Befehl.
3. **Verbindung testen:** öffnet eine ACP-Sitzung und schließt sie wieder, ohne Nachricht an die KI.
   Angezeigt werden Agent, Version, Modi und Modelle.
4. **Freigaben** für Werkzeugaufrufe des Agenten (nur im Entwicklermodus sichtbar):

   | Regel | Verhalten |
   |---|---|
   | Alles erlauben *(Standard)* | keine Rückfragen, der Agent arbeitet selbstständig |
   | Jedes Mal nachfragen | jede Anfrage erscheint in PAGER mit den Optionen des Agenten |
   | Lesen automatisch erlauben | Lesen, Suchen, Nachdenken ohne Rückfrage, sonst nachfragen |
   | Alle Werkzeuge ablehnen | nur Textantworten, **keine Dateien** |

5. **Optional:** Modell, zusätzliche Parameter, Zeitlimit (nur im Entwicklermodus) und **MCP-Server** (werden jeder Sitzung
   mitgegeben, z. B. später der TIA-MCP-Server).

PAGER gibt dem Agenten über ACP bewusst keinen eigenen Datei- oder Terminalzugriff. Der Agent
arbeitet mit seinen eigenen Werkzeugen im Arbeitsordner des Laufs, jede Freigabe läuft über PAGER.
Rückfragen des Agenten (Claude `AskUserQuestion`, Copilot `ask_user`) erscheinen als Formular.

### 3. Skills (optional)

**Einstellungen → Skills:** einen Ordner wählen. PAGER sucht darin beim Start und per **Neu
einlesen** in allen Unterordnern nach Skills (Ordner mit `SKILL.md`) und listet sie mit Name und
Beschreibung. Vor jedem Agent-Lauf werden sie nach `.claude/skills/` im Arbeitsordner kopiert. Dort
erkennen Claude Code und die Copilot CLI sie als Projekt-Skills. Bei gleichem Ordnernamen gilt der
zuerst gefundene Skill.

### 4. Ablage

**Einstellungen → Ablage**

| Feld | Bedeutung |
|---|---|
| Geteilte Ordner | zusätzliche Ordner mit Workflows (`*.yaml`), z. B. ein Netzlaufwerk des Teams, einer pro Zeile |
| Verlauf | Ordner für Prompts, Unterlagen und Ergebnisse der Läufe |
| Beispiele | mitgelieferte Beispiel-Workflows ein- oder ausblenden |

### Wenn etwas nicht klappt

| Meldung / Verhalten | Lösung |
|---|---|
| „ACP-Adapter nicht gefunden“ | `npm install -g @agentclientprotocol/claude-agent-acp` oder Befehl in den Einstellungen eintragen |
| „Anmeldung erforderlich“ | **Anmelden …** in den Einstellungen (führt `claude auth login` bzw. `copilot login` aus) |
| Agent scheint nichts zu tun | Im Entwicklermodus zeigt das Protokoll, woran er arbeitet. Offene Freigaben oben auf der Seite bestätigen |
| Keine Ergebnis-Dateien | Freigabe-Regel prüfen (Entwicklermodus): „Alle Werkzeuge ablehnen“ verhindert das Schreiben |
| Windows/macOS blockiert den Start | siehe [Installation](#installation) |

## Workflows erstellen

**Einstellungen → Workflows → ＋ Neuer Workflow** (oder Rechtsklick auf eine Kachel →
„Bearbeiten“). Der grafische Editor braucht kein YAML.

| Bereich | Inhalt |
|---|---|
| ⚙️ **Allgemein** | Name, Beschreibung, Symbol, Farbe, Kachel-Hintergrund, Kategorie, **Rückgabe**, **KI-Modell** (fest für diesen Workflow), **Feste Dateien** (gehen bei jedem Lauf automatisch mit), Speicherort |
| 📁 **Schritt** | eine Seite im Assistenten: Titel, Beschreibung, optionale Bedingung |
| 💬 **Agent-Fenster** | ein Schritt mit direktem Dialog mit dem Agenten, siehe [unten](#agent-fenster) |
| ✏️ **Frage** | Eingabeart, Text, Pflichtfeld, Hilfe, Optionen, Wertebereich, Einheit, Standardwert, Bedingung |
| 🧩 **Prompt-Vorlage** | Text mit Bausteinen, aus dem der Prompt entsteht |

- **Reihenfolge:** Schritte und Fragen per **Drag & Drop** in der Gliederung verschieben (oder ↑/↓).
  Fragen können in andere Schritte wandern, nicht in Agent-Fenster.
- **Live-Vorschau** jeder Frage und des Agent-Fensters, **Testen** vor dem Speichern, Prüfung mit
  verständlichen Hinweisen. Umbenannte IDs werden in Bedingungen und Prompt nachgezogen.
- **ID folgt dem Namen:** Solange die ID nicht von Hand vergeben wurde, ändert sie sich beim
  Umbenennen mit – auch bei schon gespeicherten Workflows; die Datei wird beim Speichern umbenannt.
- **Eingabetypen:** kurzer/langer Text, ganze Zahl, Dezimalzahl (mit Einheit, deutsches Format),
  Einfach- und Mehrfachauswahl, Ja/Nein, Skala, Datum, Datei(en) mit Dateifilter.
- **Bedingungen** blenden Fragen oder Schritte abhängig von früheren Antworten ein: Ja/Nein, „ist“,
  „ist nicht“, „ist eine von …“, „ist ausgefüllt“, „ist gleich/ungleich“. Ausgeblendetes erscheint
  nicht im Prompt.
- **Rückgabe:** *Antwort als Text* (Standard) oder **Nur Dateien des Agenten**. Bei Agent-Läufen
  endet der Prompt mit einer festen Anweisung samt Pfad zum Ordner `ergebnisse/` im Arbeitsordner.
  Bei „Nur Dateien“ ist sie verbindlich (nur Dateien dort ablegen, reiner Text als `.md`, ohne
  Rückfragen bis zum Ende). Die Chat-Antwort bleibt dann verborgen (`AGENT_ANTWORT.md`). PAGER bietet
  die Dateien als Coverflow zum Öffnen und Speichern an, im Text-Modus unter der Antwort. Solange der
  Agent arbeitet, zeigt „Nur Dateien“ eine Ladeansicht. Hilfsdateien (Skripte wie `make_pdf.py`,
  `hilfsdateien/`, Logs, Quelltexte wie `bericht.md` neben `bericht.pdf`) werden nicht angezeigt.
  Dateien, die der Agent außerhalb ablegt (z. B. `/tmp`), werden übernommen. Bei Copilot Chat gilt
  immer die Textantwort.
- **Abschluss:** „Am Ende einen Auftrag an den Agenten senden“ lässt sich abschalten – für
  Workflows, die schon in Agent-Fenstern mit dem Agenten arbeiten. „Abschließen“ zeigt dann die
  Dateien des Agenten bzw. Angaben und Gesprächsverläufe; die Prompt-Vorlage wird nicht genutzt.
- **Prompt-Vorschau:** erscheint im [Entwicklermodus](#entwicklermodus) vor dem Start und bei der
  Übergabe an Copilot Chat.

### Prompt-Vorlagen

Normaler Text mit Platzhaltern ([Jinja2](https://jinja.palletsprojects.com/en/stable/templates/)).
Bausteine fügt man per Klick ein. Leere Vorlage = Standardvorlage mit allen Antworten als Tabelle.

```jinja
# Bewertung für {{ anzeige.lieferant }}
{{ antworten_tabelle }}
{% if answers.selbstauskunft_vorhanden %}Beachte die Selbstauskunft: {{ dateien_liste }}{% endif %}
```

| Platzhalter | Inhalt |
|---|---|
| `{{ anzeige.<id> }}` / `{{ answers.<id> }}` | Antwort lesbar formatiert (`12.000 Stk.`, `Ja`) / Rohwert für Bedingungen |
| `{{ antworten_tabelle }}` | alle sichtbaren Antworten als Markdown-Tabelle |
| `{{ dateien_liste }}` / `{{ dateien_pfade }}` | Unterlagen mit Verweis auf den Anhang / mit Pfad im Arbeitsordner |
| `{{ agent.<fenster>.antwort }}` / `.verlauf` | letzte Antwort / ganzer Verlauf eines Agent-Fensters |
| `{{ heute }}`, `{{ workflow.name }}`, `{{ workflow.description }}` | Datum, Name, Beschreibung |

### Dateien & Anhänge

Copilot Chat kann keine lokalen Dateien lesen, daher **bettet PAGER den Inhalt als Text ein**
(Abschnitt „Anhänge“): Excel je Blatt als Tabelle (bis 500 × 40), PDF als Text (bis 60 Seiten), Word
als Fließtext, Textformate unverändert. Bilder und gescannte PDFs lassen sich nicht einbetten; PAGER
weist darauf hin. Grenzen: 40.000 Zeichen je Datei, Warnung ab 100.000 Zeichen Prompt-Länge.
Agenten bekommen die Dateien zusätzlich im Arbeitsordner unter `eingaben/`.

- **Feste Dateien** des Workflows (Allgemein → Feste Dateien) gehen bei jedem Lauf mit
  (`eingaben/_fest/`, im Prompt als „Feste Unterlagen“).
- **PDFs mit mehr als 100 Seiten**, die im Workflow hochgeladen werden, zerlegt vor dem Hauptlauf ein
  Hilfs-Agent in einer eigenen Sitzung vollständig in Markdown-Teile zu je 20 Seiten. Der Hauptlauf
  bekommt die Vorlage plus die Liste der Teile. Fehlende Teile ergänzt PAGER aus dem extrahierten Text.
- **Ergebnis-Dateien** heißen immer `<Workflow>_<Datum>_ATLai.<endung>`.

## Agent-Fenster

Ein Schritt kann statt Fragen ein **Agent-Fenster** sein (**＋ Schritt ▾ → 💬 Agent-Fenster**): der
rohe Output des Agenten (Text, Gedanken, Werkzeugaufrufe, Plan, Freigaben) und ein Eingabefeld
(`Strg+Enter` sendet). Rückfragen beantwortet man per `↑`/`↓`, `Leertaste` und `Enter` oder mit
eigenem Text. Modi und Modelle lassen sich umschalten, im Entwicklermodus zeigt **Rohdaten** jede
ACP-Nachricht.

| Einstellung | Bedeutung |
|---|---|
| Startnachricht | erste Nachricht mit denselben Bausteinen wie die Prompt-Vorlage; leer = Nutzer beginnt |
| Automatisch senden | Startnachricht beim Öffnen sofort senden |
| „Weiter“ erst nach Antwort | Schritt gilt erst als erledigt, wenn der Agent geantwortet hat |
| Eingabehinweis | grauer Text im leeren Eingabefeld |
| Anzeige | Bestandteile ein-/ausblenden: `show_status`, `show_controls`, `show_thoughts`, `show_tools`, `show_plan`, `show_system`, `show_input` (alle an) |

Alle Agent-Fenster eines Laufs und der abschließende Auftrag teilen sich **eine Sitzung**, der
Agent kennt also das bisherige Gespräch. Verläufe liegen als `agent_<schritt>.md` im Arbeitsordner.
Im Modus Copilot Chat lässt sich der Schritt überspringen.

## Chat

**Seitenleiste → Chat:** freier Chat mit dem KI-Agenten im Stil der Claude-Desktop-App. Die eigenen
Nachrichten stehen als Sprechblasen rechts, die Antworten des Agenten als Markdown. Darüber
erscheinen kleine Arbeitsschritte, darunter **⧉ Kopieren**.

- **Eingabe:** Enter sendet, Umschalt+Enter macht eine neue Zeile. Während einer Antwort wird der
  Senden-Knopf zu **■ Stopp**.
- **Anhänge:** **+** oder Dateien auf das Fenster ziehen. Sie werden nach `anhaenge/` im Chat-Ordner
  kopiert, der Agent liest sie von dort.
- **Rückfragen und Freigaben** des Agenten erscheinen direkt über dem Eingabefeld.
- **✎ Neuer Chat** beginnt neu. Je Chat gibt es einen Ordner unter `<Datenordner>/chats/` mit
  `chat.json` und `chat.md`.
- **Chat-Verlauf (☰):** frühere Chats durchsuchen, öffnen und fortsetzen (der Agent bekommt den
  bisherigen Verlauf mit der ersten neuen Nachricht), löschen.
- **Voraussetzung:** Übergabe „KI-Agent über ACP“ oder Demo-Modus.

Der Agent kennt PAGER: Der mitgelieferte Skill **`pager-hilfe`**
(`src/pager/resources/skills/pager-hilfe/`) beschreibt Bedienung und Technik vollständig. PAGER
gibt ihn jeder Agent-Sitzung mit, auch Workflows und Agent-Fenstern. Neue Funktionen müssen dort
nachgetragen werden (siehe `CLAUDE.md`). `tests/test_help_skill.py` prüft das.

## Lessons Learned

**Seitenleiste → Lessons Learned** sammelt, was der Agent früher falsch verstanden hat und wie es
richtig ist. Jede Lesson folgt dem Muster *Wenn … → dann richtig … → nicht … → weil …*.

- **Korrektur im Chat:** Stellt man im Agent-Fenster eine Fehlinterpretation richtig, meldet der
  Agent sie als **Entwurf**. Der Entwurf landet im **Posteingang**, die Zahl am Symbol zeigt offene
  Einträge. Erst nach **Bestätigen** bekommt der Agent die Lesson.
- **Abruf:** Zu Beginn einer Aufgabe holt sich der Agent höchstens 5 passende bestätigte Lessons, vor
  riskanten Schritten sucht er gezielt danach.
- **Editor:** Lessons von Hand anlegen oder Entwürfe nachschärfen, mit Live-Vorschau und
  Geltungsbereich (Projekt = Workflow-Name, Modul, Werkzeug, Dateitypen, Tags). Der **Abruftest** zeigt,
  ob der Agent die Lesson bei einer Beispielaufgabe fände. Mit **Ersetzt** wird eine ältere Lesson zu
  „veraltet“.
- **Erneut aufgetreten:** Meldet der Agent einen Fehler, zu dem es schon eine bestätigte Lesson gibt,
  wird sie rot markiert. Dann besser Titel oder Geltungsbereich überarbeiten.

Dafür ist nichts einzurichten: Bei „KI-Agent über ACP“ übergibt PAGER jeder Sitzung den
MCP-Server `lessons`. PAGER startet ihn selbst (`PAGER --lessons-mcp`). Dazu kommen der Skill
`lessons-learned` und ein kurzer Hinweis in `.claude/CLAUDE.md` bzw.
`.github/copilot-instructions.md` im Arbeitsordner. Abschalten lässt sich das unter
**Einstellungen → Lessons Learned**. Über MCP kann der Agent nur Entwürfe anlegen und bestätigte
Lessons lesen. Bestätigen, Bearbeiten und Löschen geht nur in PAGER.

## Daten & Ablage

| Was | Windows | macOS |
|---|---|---|
| Einstellungen | `%APPDATA%\PAGER\settings.json` | `~/Library/Application Support/PAGER/settings.json` |
| Eigene Workflows | `%APPDATA%\PAGER\workflows\*.yaml` | `~/Library/Application Support/PAGER/workflows/` |
| Verlauf (je Lauf ein Ordner) | `%LOCALAPPDATA%\PAGER\runs\` | `~/Library/Application Support/PAGER/runs/` |
| Chats (je Chat ein Ordner) | `%LOCALAPPDATA%\PAGER\chats\` | `~/Library/Application Support/PAGER/chats/` |
| Lessons Learned (SQLite) | `%LOCALAPPDATA%\PAGER\lessons.db` | `~/Library/Application Support/PAGER/lessons.db` |

Ein Lauf-Ordner enthält `AUFTRAG.md` (Prompt), `eingaben/` (Kopien der Unterlagen),
`ergebnisse/` (Dateien des Agenten), `agent_<schritt>.md` (Verläufe), das Ergebnis und `meta.json`.

PAGER selbst sendet keine Daten ins Netz. Im Chat-Modus übergibt der Nutzer den Prompt selbst, im
ACP-Modus sendet der gewählte Agent die Daten an seinen Dienst. Es gelten die KI-Richtlinien eurer
Organisation.

<details>
<summary><b>Workflow-Dateiformat (YAML)</b></summary>

Workflows sind reine Konfiguration. Man kann sie von Hand bearbeiten und per **Importieren …**
übernehmen.

```yaml
id: lieferantenbewertung
name: Lieferantenbewertung
category: Einkauf
icon: 🚚
color: '#1F9D6B'
result_mode: files          # optional: nur Dateien des Agenten zurückgeben
final_request: false        # optional: am Ende keinen Auftrag an den Agenten senden
steps:
- id: grunddaten
  title: Grunddaten
  questions:
  - {id: lieferant, label: Name des Lieferanten, type: text, required: true}
  - id: selbstauskunft
    label: Selbstauskunft
    type: files
    filter: PDF (*.pdf);;Alle Dateien (*)
    show_if: {question: lieferant}
- id: rueckfragen
  title: Rückfragen
  kind: agent
  agent: {prompt: "Prüfe die Angaben zu {{ anzeige.lieferant }}.", show_thoughts: false}
prompt: |
  Bewerte {{ anzeige.lieferant }}.
  {{ antworten_tabelle }}
```

Frage-Felder: `id`, `label`, `type`, `required`, `help`, `placeholder`, `default`, `options`, `min`,
`max`, `unit`, `filter`, `scale_labels`, `show_if`. Bedingungen: `show_if: <id>` oder
`show_if: {question: <id>, equals | not_equals | in: …}`.
</details>

## Entwicklung

```bash
uv sync               # Abhängigkeiten
uv run pager          # App starten
uv run pytest -q      # Tests (Modell, Editor, Prompt, Extraktion, Skills, ACP mit simuliertem Agenten)
```

<details>
<summary><b>Aufbau des Codes</b></summary>

```text
src/pager/
├── app.py, config.py      Einstieg, Einstellungen und Pfade
├── core/                  UI-unabhängige Logik: Modell, Editor-Logik, Prompt, Extraktion, Arbeitsordner, Skills
├── agent/                 ACP-Client, Sitzungen, Ereignisse, Agent-Profile, Demo-Agent
├── lessons/               Lessons-Learned: Datenbank (store), MCP-Server „lessons“, Einbindung (provision)
├── copilot/               Backends für den abschließenden Auftrag: ACP, Copilot CLI (alt), Demo
├── resources/             Logo, App-Icon, mitgelieferte Workflows und Skills (pager-hilfe)
└── ui/                    PySide6-Oberfläche: pages/ (Start, Chat, Assistent, Übergabe, Lauf, Verlauf, Lessons, Einstellungen, Editor), widgets/
```

- **Neuer Fragetyp:** `QuestionType` in `core/workflow.py`, Widget in `ui/widgets/fields.py`
  (`FIELD_TYPES`), Eintrag in `QUESTION_TYPES` (`core/authoring.py`).
- **Neues Backend:** `copilot.base.Backend` implementieren, in `create_backend` und `config.BACKENDS`
  registrieren.
- **Weiterer ACP-Agent:** Profil in `agent/profiles.py` (`AGENTS`, `build_launch`, `run_checks`,
  `login_command`). Zum Testen reicht „Eigener ACP-Agent“.
</details>

### Build & Release

Ein Tag `v*` startet [`.github/workflows/release.yml`](.github/workflows/release.yml): Build auf
Windows und macOS, Tests, Starttest und Release mit dem Text aus
[`.github/release-notes.md`](.github/release-notes.md).

```bash
git tag v0.5.0 && git push origin v0.5.0      # vorher Version in pyproject.toml und __init__.py anheben
```

Lokal wird für das eigene System gebaut (Icon aus `resources/app-icon.png`, PyInstaller, Ergebnis in
`release/`). macOS-Bundles werden ad hoc signiert, nicht notarisiert.

```bash
uv run python scripts/build.py --package             # macOS: dist/PAGER.app
uv run python scripts/build.py --onefile --package   # Windows: dist\PAGER\PAGER.exe + Einzeldatei
```

## Roadmap

- [x] KI-Agent über ACP (Claude Code) mit Agent-Fenstern, Freigaben, Skills und Ergebnis-Dateien
- [x] Fertige Programme für Windows und macOS über GitHub Releases
- [x] Lessons-Learned-Bibliothek mit MCP-Server, Posteingang und Editor (Phase 1 + Teile von 2/3)
- [x] Chat mit dem Agenten (Anhänge, Rückfragen) und mitgelieferter Hilfe-Skill `pager-hilfe`
- [x] Chat: frühere Chats wieder öffnen (0.6.0)
- [x] Einführung, feste Dateien, Modell je Workflow, große PDFs, responsives Fenster (0.6.0)
- [x] Entwicklermodus in Lila, „CLI“-Fenster mit der rohen Ausgabe je Agent (0.6.1)
- [ ] Lessons: KI-Ausfüllhilfe, semantische Suche (Embeddings), „Als Lesson speichern“ im Chat, Statistikseite
- [ ] Umstellung auf die GitHub Copilot CLI (`copilot --acp`) auf der Ziel-GHE
- [ ] TIA-Integration über Agent-Fenster und TIA-MCP-Server
- [ ] Praxistest mit echten Workflows
- [ ] Rechte, Versionierung und Freigabe für geteilte Workflows; Vorlagen-Galerie
- [ ] Excel-Export strukturierter Antworten
- [ ] Installer (MSI), Signierung/Notarisierung, Auto-Update, englische Oberfläche

## FAQ

<details>
<summary><b>Warum fügt PAGER den Prompt nicht selbst in Copilot Chat ein?</b></summary>

Copilot Chat hat keine offizielle Schnittstelle für Drittprogramme. PAGER bleibt daher bei
Zwischenablage und Browser. Automatisch geht es über den Modus „KI-Agent über ACP“.
</details>

<details>
<summary><b>Was passiert, wenn ich die Übergabe unterbreche?</b></summary>

Der Lauf bleibt im **Verlauf** als „📋 Wartet auf Antwort“. Ein Doppelklick öffnet die Übergabe
erneut und kopiert den Prompt wieder.
</details>

<details>
<summary><b>Wie teilen wir Workflows im Team?</b></summary>

Einen gemeinsamen Ordner unter **Einstellungen → Ablage** eintragen und ihn im Editor als
**Speicherort** wählen. Alle mit demselben Ordner sehen den Workflow auf der Startseite.
</details>

<details>
<summary><b>Kann ich Bilder oder gescannte PDFs verwenden?</b></summary>

Ja, aber ihr Inhalt wird nicht eingebettet. Im Chat-Modus hängt man sie selbst an (PAGER öffnet auf
Wunsch den Ordner). Ein Agent kann sie direkt aus `eingaben/` lesen.
</details>

---

<sub>Internes Projekt · privates Repository · alle Rechte vorbehalten.</sub>

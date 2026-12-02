# Workflows erstellen und bearbeiten

## Editor öffnen

- **Neu:** Einstellungen → Workflows → **＋ Neuer Workflow** (oder auf der leeren Startseite
  „＋ Ersten Workflow anlegen“).
- **Bearbeiten:** Rechtsklick auf eine Kachel → „✎ Bearbeiten“, oder Einstellungen → Workflows →
  Eintrag wählen → **✎ Bearbeiten** (Doppelklick geht auch).
- **Duplizieren / Löschen / Importieren …** ebenfalls unter Einstellungen → Workflows.
  **📂 Ordner öffnen** zeigt den Speicherort.
- Mitgelieferte Beispiele lassen sich nicht direkt ändern: Beim Bearbeiten legt PAGER eine eigene
  Kopie an. Löschen geht nicht, ausblenden schon (Einstellungen → Ablage → Beispiele).

## Aufbau des Editors

- **Kopfzeile:** ← Zurück, Symbol und Name, Speicherstatus und Pfad, **✅ Bereit** bzw.
  **⚠️ n Hinweise** (Prüfung mit verständlichen Meldungen), **▶ Testen** (Workflow ausprobieren,
  ohne zu speichern), **Speichern**.
- **Links „Aufbau“:** Gliederung mit ⚙️ Allgemein, Schritten, Fragen und 🧩 Prompt-Vorlage.
  **＋ Schritt ▾** (📁 Schritt mit Fragen / 💬 Agent-Fenster), **＋ Frage ▾** (Fragetyp wählen).
  Darunter „Auswahl:“ ↑ ↓ (verschieben), ⧉ (duplizieren), 🗑 (löschen).
  Schritte und Fragen lassen sich per **Drag & Drop** verschieben; Fragen können in andere Schritte
  wandern, aber nicht in Agent-Fenster.
- **Rechts:** Formular des gewählten Elements, darunter eine **Live-Vorschau**.
- Kurze graue Hinweise unter Feldern; das **„?“** daneben öffnet die ausführliche Erklärung.
- Ungespeicherte Änderungen: Beim Verlassen fragt PAGER nach.
- Bei schmalem Fenster wird die Gliederung schmaler (ohne „Auswahl:“) und die Beschriftungen stehen
  über den Feldern statt daneben.

## ⚙️ Allgemein

| Feld | Bedeutung |
|---|---|
| Name * | erscheint auf der Kachel; die ID folgt dem Namen, solange sie nicht von Hand gesetzt wurde |
| Beschreibung | Text auf der Kachel |
| Symbol & Farbe | Emoji-Auswahl und Akzentfarbe |
| Hintergrund | Farbe der Kachel, Weiß = keine (`background`) |
| Kategorie | gruppiert die Kacheln auf der Startseite |
| Rückgabe | **Antwort als Text** oder **Nur Dateien des Agenten** (`result_mode: text / files`) |
| Abschluss | „Auftrag am Ende senden“ (`final_request`) – aus, wenn schon in Agent-Fenstern gearbeitet wird |
| KI-Modell | festes Modell für diesen Workflow (`model`), z. B. `opus`, `sonnet`, `haiku` bei Claude Code; Vorschläge je nach Agent, frei eintragbar. Leer = Modell aus den Einstellungen. Gilt für Agent-Fenster, den abschließenden Auftrag und den Hilfs-Agenten für große PDFs. PAGER startet den Agenten mit diesem Modell und wählt es zusätzlich über die Modell-Option des Agenten aus, falls er sie anbietet |
| Feste Dateien | Dateien, die bei **jedem Lauf automatisch** mitgegeben werden (`fixed_files`), z. B. Vorlage, Norm, Preisliste. **＋ Datei hinzufügen …**, Drag & Drop, **Entfernen**. ⚠️ „nicht gefunden“ = Datei fehlt (Lauf läuft trotzdem, mit Warnung). Liegt eine Datei im Ordner der Workflow-Datei, wird sie relativ gespeichert und wandert mit einem geteilten Ordner mit; sonst absoluter Pfad |
| Speicherort | „Meine Workflows (lokal)“ oder ein geteilter Ordner aus Einstellungen → Ablage |
| Erweitert → ID | Kurzname, zugleich Dateiname (`<id>.yaml`); Umbenennen benennt die Datei beim Speichern um |
| Erweitert → Ergebnis-Datei | Dateiname der Textantwort im Lauf-Ordner (`output_name`, Standard `ergebnis.md`). Zurückgegebene Dateien und Speichervorschläge heißen immer `<Workflow>_<Datum>_ATLai.<endung>` |
| Erweitert → Reihenfolge | Sortierung auf der Startseite, kleiner = weiter vorne (`order`) |

**Rückgabe „Nur Dateien“:** Der Prompt endet mit einer verbindlichen Anweisung, alle Ergebnisse als
Dateien in `ergebnisse/` abzulegen (Text als `.md`, Hilfsdateien nach `hilfsdateien/`, ohne Rückfragen).
Die Chat-Antwort wird nicht angezeigt (liegt als `AGENT_ANTWORT.md` vor). PAGER zeigt nur relevante
Dateien: Skripte, Logs, Hilfsordner und Quelltexte neben fertigen Dokumenten (z. B. `bericht.md`
neben `bericht.pdf`) werden ausgeblendet; Dateien, die der Agent außerhalb ablegt (z. B. `/tmp`),
werden übernommen. Bei Copilot Chat gilt immer die Textantwort.

## 📁 Schritt

| Feld | Bedeutung |
|---|---|
| Titel * | Überschrift der Seite im Assistenten |
| Beschreibung | Erklärtext über den Fragen |
| Sichtbarkeit | Bedingung, wann der ganze Schritt erscheint |
| Erweitert → ID | interner Name |

## 💬 Agent-Fenster (Schritt-Art `kind: agent`)

Ein Schritt, in dem der Nutzer direkt mit dem Agenten schreibt. Voraussetzung: Übergabe „KI-Agent
über ACP“ oder Demo. In Copilot Chat lässt er sich überspringen.

| Feld | Bedeutung | YAML (`agent:`) |
|---|---|---|
| Startnachricht | erste Nachricht; Bausteine wie in der Prompt-Vorlage; leer = Nutzer beginnt | `prompt` |
| Verhalten | „Automatisch senden“ (Startnachricht beim Öffnen senden) / „„Weiter“ erst nach Antwort“ (erst weiter, wenn der Agent geantwortet hat) | `auto_start`, `require_reply` |
| Anzeige | Statuszeile, Modus/Modell-Wahl, Gedanken, Werkzeugaufrufe, Plan, Systemhinweise, Eingabefeld | `show_status`, `show_controls`, `show_thoughts`, `show_tools`, `show_plan`, `show_system`, `show_input` |
| Eingabehinweis | grauer Text im leeren Eingabefeld | `placeholder` |
| Sichtbarkeit | Bedingung | `show_if` (am Schritt) |

Antworttext, Rückfragen und Freigaben sind immer sichtbar; ACP-Rohdaten nur im Entwicklermodus
(`raw_toggle`, `show_raw` sind ältere Schlüssel). Ohne Eingabefeld läuft nur die Startnachricht.
In der Prompt-Vorlage: `{{ agent.<schritt-id>.antwort }}` (letzte Antwort) und `.verlauf` (ganzes Gespräch).

## ✏️ Frage

| Feld | Bedeutung | YAML |
|---|---|---|
| Art der Eingabe | Fragetyp (siehe unten) | `type` |
| Frage * | Beschriftung | `label` |
| Pflichtfeld | muss ausgefüllt werden | `required` |
| Hilfetext | Hinweis unter der Frage | `help` |
| Platzhalter | grauer Beispieltext im leeren Feld (Text, Zahl) | `placeholder` |
| Antwortoptionen | Liste für Auswahlfragen; Wert wird automatisch erzeugt, optional mit Beschreibung | `options` |
| Wertebereich | min./max. für Zahlen und Skala | `min`, `max` |
| Einheit | z. B. Stk., €, kg (Zahlen) | `unit` |
| Skalen-Beschriftung | Text links/rechts | `scale_labels` |
| Erlaubte Dateien | Filter: Alle Dateien, PDF, Excel / CSV, Word / Text, Bilder, CAD, E-Mails oder eigener wie „Zeichnungen (*.pdf *.dxf)“ | `filter` |
| Standardwert | Vorbelegung | `default` |
| Sichtbarkeit | Bedingung | `show_if` |
| Erweitert → ID | Name der Antwort in der Prompt-Vorlage; Umbenennen passt Bedingungen und Prompt an | `id` |

### Fragetypen

| Typ (`type`) | Anzeige | Hinweis |
|---|---|---|
| `text` | Kurzer Text | einzeilig |
| `textarea` | Langer Text | mehrzeilig |
| `integer` | Ganze Zahl | mit Einheit, Wertebereich |
| `number` | Dezimalzahl | deutsches Format, Einheit |
| `choice` | Einfachauswahl | genau eine Option |
| `multichoice` | Mehrfachauswahl | beliebig viele |
| `bool` | Ja / Nein | |
| `scale` | Skala | z. B. 1 bis 5 mit Beschriftung |
| `date` | Datum | Kalender |
| `file` | Eine Datei | Drag & Drop |
| `files` | Mehrere Dateien | Drag & Drop |

### Bedingungen (Sichtbarkeit)

Fragen und Schritte können von **vorherigen** Fragen abhängen. Je nach Typ der Bezugsfrage:
„mit Ja/Nein beantwortet“, „ist“ / „enthält“, „ist nicht“, „ist eine von …“ / „enthält eine von …“,
„ist beantwortet“ / „ist ausgefüllt“, „ist gleich“ / „ist ungleich“. Ausgeblendetes erscheint nicht
im Prompt. YAML: `show_if: <id>` (ausgefüllt) oder `show_if: {question: <id>, equals | not_equals | in: …}`.

## 🧩 Prompt-Vorlage

Text, der mit den Antworten gefüllt und an Copilot bzw. den Agenten übergeben wird (Jinja2).
Ein Klick auf einen **Baustein** fügt ihn an der Cursorposition ein. Leere Vorlage = Standardvorlage
(alle Antworten als Tabelle, Unterlagen, Ergebnisse der Agent-Fenster). **Standardvorlage
einfügen** ersetzt den Text durch diese. Darunter: **👁 Vorschau mit Beispielantworten**.
Ein Banner warnt vor Fragen, die in der Vorlage nicht vorkommen.

| Baustein | Inhalt |
|---|---|
| `{{ anzeige.<id> }}` | Antwort lesbar formatiert (`12.000 Stk.`, `Ja`) |
| `{{ answers.<id> }}` | Rohwert (für Bedingungen) |
| `{{ antworten_tabelle }}` | alle sichtbaren Antworten als Markdown-Tabelle |
| `{{ dateien_liste }}` | Unterlagen mit Verweis auf den Anhang |
| `{{ dateien_pfade }}` | Unterlagen mit Pfad im Arbeitsordner |
| `{{ agent.<fenster>.antwort }}` / `{{ agent.<fenster>.verlauf }}` | Ergebnis eines Agent-Fensters |
| `{{ heute }}` | heutiges Datum (TT.MM.JJJJ) |
| `{{ workflow.name }}`, `{{ workflow.description }}` | Name, Beschreibung |

Fortgeschritten: `{% if answers.<id> %} … {% endif %}` für Abschnitte, die nur bei bestimmten
Antworten erscheinen.

### Dateien und Anhänge

Copilot Chat kann keine lokalen Dateien lesen, deshalb **bettet PAGER den Inhalt als Text ein**
(Abschnitt „Anhänge“ am Ende): Excel je Blatt als Tabelle (bis 500 Zeilen × 40 Spalten), PDF als
Text (bis 60 Seiten), Word als Fließtext, Textformate unverändert. Grenzen: 40.000 Zeichen je Datei,
Warnung ab 100.000 Zeichen Prompt-Länge. Bilder und gescannte PDFs lassen sich nicht einbetten
(PAGER weist darauf hin). Agenten bekommen die Dateien zusätzlich im Arbeitsordner unter `eingaben/`.

**Feste Dateien** (Allgemein → Feste Dateien) erscheinen wie hochgeladene Unterlagen unter der
Beschriftung „Feste Unterlagen“ in `{{ dateien_liste }}`, `{{ dateien_pfade }}` und den Anhängen und
liegen im Arbeitsordner unter `eingaben/_fest/`.

**PDFs mit mehr als 100 Seiten**, die der Nutzer hochlädt, werden bei Agent-Läufen nicht eingebettet:
Ein Hilfs-Agent zerlegt sie vorab in Markdown-Teile zu je 20 Seiten. In `{{ dateien_liste }}` steht dann
„Anhang n, zerlegt in M Markdown-Teile“, der Abschnitt „Anhänge“ listet die Pfade der Teile mit
Seitenbereichen.

## Testen und Speichern

- **▶ Testen** startet den Workflow im Assistenten („← Zurück zum Editor“).
- **Speichern** schreibt `<id>.yaml` in den gewählten Speicherort; Startseite und Liste werden neu geladen.
- Team-Workflows: geteilten Ordner unter Einstellungen → Ablage eintragen und im Editor als
  Speicherort wählen.

## YAML-Format (für Fortgeschrittene)

Workflows sind reine YAML-Dateien und lassen sich von Hand bearbeiten und per **Importieren …** übernehmen.

```yaml
id: lieferantenbewertung
name: Lieferantenbewertung
description: Bewertet einen Lieferanten
category: Einkauf
order: 100
icon: 🚚
color: '#1F9D6B'
background: '#E3F5EC'
result_mode: files        # text | files
final_request: true
output_name: ergebnis.md
model: sonnet             # leer/fehlt = Modell aus den Einstellungen
fixed_files:              # bei jedem Lauf mitgeben (relativ zum Workflow-Ordner oder absolut)
- bewertungsschema.xlsx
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

Workflow-Schlüssel: `id`, `name`, `description`, `category`, `order`, `icon`, `color`, `background`,
`version`, `owner`, `output_name`, `result_mode`, `show_prompt_preview`, `final_request`, `model`,
`fixed_files`, `steps`, `prompt`.
Schritt: `id`, `title`, `description`, `kind` (`questions` | `agent`), `show_if`, `agent`, `questions`.
Frage: `id`, `label`, `type`, `required`, `help`, `placeholder`, `default`, `options`, `min`, `max`,
`unit`, `filter`, `scale_labels`, `show_if`.

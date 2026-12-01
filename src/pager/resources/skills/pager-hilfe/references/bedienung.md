# Bedienung von PAGER

## Startseite (Seitenleiste → Start)

- Zeigt alle Workflows als Kacheln, gruppiert nach **Kategorie** (Überschrift in Großbuchstaben).
  Die Kachel zeigt Symbol, Name, Beschreibung, Anzahl Schritte/Fragen und ggf. „💬 Agent-Fenster“.
- **Klick auf eine Kachel** startet den Workflow (die Kachel „wächst“ zur Seite auf).
- **Rechtsklick** → „▶ Starten“ oder „✎ Bearbeiten“.
- Ohne eigene Workflows erscheint „Noch keine Workflows“ mit **＋ Ersten Workflow anlegen** und
  **Importieren …**.
- Woher Workflows kommen: mitgelieferte Beispiele (abschaltbar), eigener Ordner, geteilte Ordner aus
  **Einstellungen → Ablage**. Beim Zurückkehren zur Startseite wird neu eingelesen.
- Fehlerhafte Workflow-Dateien werden oben als Warnung gemeldet.
- Mitgeliefertes Beispiel: **„Agent-Direktkontakt (Test)“** – zum Ausprobieren eines Agent-Fensters
  (im Demo-Modus simuliert `/werkzeug` eine Freigabe, `/frage` eine Rückfrage).

## Workflow ausführen (Assistent)

1. Kachel anklicken. Oben stehen Titel und „Schritt X von Y“, links bzw. oben ein Schrittzähler.
2. Fragen beantworten. **Pflichtfelder sind mit * markiert**; „Weiter →“ prüft sie.
   - Dateien per Drag & Drop in das Feld ziehen oder „Durchsuchen …“.
   - Zahlen im deutschen Format (`12.000,5`), Einheiten werden angezeigt.
   - Fragen/Schritte mit Bedingung erscheinen erst, wenn die Bedingung erfüllt ist.
3. **Agent-Fenster-Schritte**: Dort schreibt man direkt mit dem Agenten (siehe unten). Je nach
   Workflow geht es erst weiter, wenn der Agent geantwortet hat. In Copilot Chat lässt sich der
   Schritt überspringen.
4. **Überprüfen & starten** („Alles bereit?“): alle Angaben je Schritt, **✎** springt zum Schritt.
   „Übergabe: …“ zeigt den Modus. Im Entwicklermodus gibt es **▸ Prompt-Vorschau anzeigen**.
5. Der letzte Knopf heißt je nach Lage **▶ Start** (Agent/Demo), **📋 Prompt erstellen** (Copilot Chat)
   oder **✓ Abschließen** (Workflow ohne abschließenden Auftrag). „← Start“ verlässt den Assistenten.

### Agent-Fenster im Workflow

- Zeigt den Output des Agenten: Antworttext, Gedanken (grau/kursiv), Werkzeugaufrufe, Plan,
  Systemhinweise – je nach Workflow-Einstellung „Anzeige“.
- Eingabefeld unten, **Strg+Enter** (macOS ⌘+Enter) sendet, „Senden ➤“.
- **Rückfragen** des Agenten (Auswahlfragen) erscheinen als violettes Formular: `↑`/`↓` wählen,
  `Leertaste` ankreuzen, `Enter` antwortet; „Überspringen“ oder „Abbrechen“ möglich; bei Auswahlfragen
  gibt es ein Feld „Eigene Antwort“.
- **Freigaben** (nur wenn die Freigabe-Regel nachfragt) erscheinen gelb mit den Optionen des Agenten.
- Modus- und Modellwahl, falls der Agent sie anbietet. **↻ Neu verbinden** bei Verbindungsverlust,
  **Anmelden …** bei fehlender Anmeldung. Im Entwicklermodus **{ } Rohdaten** (ACP-Nachrichten).
- Alle Agent-Fenster eines Laufs und der abschließende Auftrag teilen sich **eine Sitzung** – der
  Agent kennt das bisherige Gespräch. Meldet der Agent dabei eine Korrektur als Lesson, erscheint
  „💡 Lesson-Entwurf erfasst …“.

## Übergabe an Copilot Chat (Modus „Copilot Chat“)

Seite „Übergabe an Copilot Chat“ in drei Schritten:
1. **Prompt ist in der Zwischenablage** – Zeichenzahl und eingebettete Dateien; **📋 Erneut kopieren**,
   ggf. **📂 Unterlagen-Ordner öffnen** (für Dateien, die nicht eingebettet werden konnten, z. B. Bilder).
2. **In Copilot Chat einfügen und absenden** – **↗ Copilot Chat öffnen** öffnet die Chat-Adresse.
3. **Antwort hier einfügen** – Antwort in Copilot kopieren, mit Strg+V oder **📥 Aus Zwischenablage
   einfügen** einfügen, dann **Ergebnis übernehmen →**.
- **Später fortsetzen** lässt den Lauf im Verlauf als „📋 Wartet auf Antwort“ stehen; Doppelklick
  dort öffnet die Übergabe erneut und kopiert den Prompt wieder.
- **✎ Angaben anpassen** führt zurück in den Assistenten.

## Lauf und Ergebnis (Modus „KI-Agent über ACP“, Demo, Copilot CLI)

- Während der Agent arbeitet: Status, Laufzeit, Arbeitsschritte (z. B. „Datei lesen“), offene
  Freigaben/Rückfragen oben auf der Seite; **■ Abbrechen**.
- Ergebnis: Antwort als formatierter Text **oder** (Rückgabe „Nur Dateien“) die Dateien des Agenten
  als Coverflow zum Öffnen und Speichern (**Öffnen**, **Speichern unter …**, **Alle speichern …**).
  Im Text-Modus stehen erstellte Dateien unter der Antwort.
- Aktionen: **📂 Arbeitsordner**, **✎ Angaben anpassen** (gleicher Workflow, Antworten vorausgefüllt),
  **Markdown speichern …**, **PDF exportieren …**, **Neuer Durchlauf**.
- Workflows ohne abschließenden Auftrag zeigen nach „Abschließen“ die Dateien des Agenten bzw. die
  Angaben und Gesprächsverläufe.

## Chat (Seitenleiste → Chat)

Freier Chat mit dem KI-Agenten im Stil der Claude-Desktop-App.
- Voraussetzung: **Einstellungen → Verbindung zur KI → Übergabe = „KI-Agent über ACP“** (oder Demo-Modus).
  Sonst zeigt die Seite „Der Chat braucht einen KI-Agenten“ mit **⚙️ Zu den Einstellungen**.
- Beim Öffnen verbindet PAGER sich schon mit dem Agenten; der Status steht oben rechts
  (gelb = verbindet, grün = bereit, blau = antwortet, rot = Fehler).
- Leerer Chat: „Wie kann ich helfen?“ mit Vorschlägen (z. B. „Was kann PAGER alles?“).
- **Eingabe:** Enter sendet, Umschalt+Enter = neue Zeile. Das Feld wächst bis 8 Zeilen.
- **Anhänge:** **+** im Eingabefeld oder Dateien auf das Fenster ziehen. Angehängte Dateien
  erscheinen als Chips (✕ entfernt) und werden beim Senden nach `anhaenge/` im Chat-Ordner kopiert;
  der Agent liest sie von dort.
- Während der Agent antwortet, wird der Senden-Knopf zum **■ Stopp**.
- **Rückfragen** und **Freigaben** erscheinen direkt über dem Eingabefeld (Bedienung wie im Agent-Fenster).
- Antworten des Agenten: Markdown (Überschriften, Listen, Tabellen, Code), darüber kleine
  Arbeitsschritte (⚙ … ✓). **⧉ Kopieren** unter jeder Antwort kopiert sie als Markdown.
- **✎ Neuer Chat** beginnt neu (neue Sitzung, neuer Ordner). **↻ Neu verbinden** / **Anmelden …**
  erscheinen bei Verbindungsproblemen.
- Der Agent im Chat kennt PAGER über diesen Skill und nutzt – falls aktiv – Lessons Learned.
- Ablage: `<Datenordner>/chats/<Datum_Uhrzeit>/` mit `chat.md` (Verlauf) und `anhaenge/`.
  Frühere Chats lassen sich (noch) nicht in der App wieder öffnen; der Verlauf liegt als Datei vor.
- Nach dem Speichern geänderter Einstellungen verbindet der Chat beim nächsten Senden neu.

## Verlauf (Seitenleiste → Verlauf)

- Tabelle aller Läufe: Datum, Workflow, Betreff, Status (✅ Fertig, ⛔ Fehler, ⏹ Abgebrochen,
  ⏳ Unterbrochen, 📋 Wartet auf Antwort, 💬 Agent-Fenster offen).
- Doppelklick oder **Ergebnis öffnen**; **📂 Ordner öffnen** zeigt den Arbeitsordner; **⟳ Aktualisieren**.
- Ablageort: **Einstellungen → Ablage → Verlauf** (Tooltip über der Anzahl zeigt den Pfad).

## Lessons Learned (Seitenleiste → Lessons Learned)

Kurzfassung – Details in `lessons-learned.md`: **Bibliothek** (bestätigte Lessons als Liste, Klick
klappt Details auf), **Posteingang (n)** (Entwürfe des Agenten bestätigen/verwerfen), **Archiv**
(verworfen/veraltet), **＋ Neue Lesson** öffnet den Editor.

## Einstellungen

Siehe `einstellungen.md`. Schnellweg zur Verbindung: **Einstellungen → PAGER einrichten →
Einrichtung starten** (Assistent mit automatischem Verbindungstest).

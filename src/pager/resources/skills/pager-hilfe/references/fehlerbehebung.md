# Fehlerbehebung und häufige Fragen

## Meldungen und Lösungen

| Meldung / Verhalten | Lösung |
|---|---|
| „ACP-Adapter nicht gefunden“ / „Der ACP-Adapter für Claude Code wurde nicht gefunden“ | Node.js installieren, dann `npm install -g @agentclientprotocol/claude-agent-acp` – oder Einstellungen → Verbindung zur KI → **Installieren …**; alternativ Befehl unter „ACP-Adapter“ eintragen |
| „Die GitHub Copilot CLI wurde nicht gefunden“ | `npm install -g @github/copilot` (oder `winget install GitHub.Copilot`), ggf. Pfad unter „Copilot CLI“ eintragen |
| „Anmeldung erforderlich“ | **Anmelden …** (Einstellungen, Chat oder Agent-Fenster) öffnet ein Terminal mit `claude auth login` bzw. `copilot login --host <GHE-Adresse>`; danach **↻ Neu verbinden** |
| „Zeitüberschreitung beim Verbindungsaufbau“ | Erster Start über npx dauert länger – erneut testen; Adapter einmalig global installieren |
| „Der Agent ist nicht bereit.“ | Verbindung noch im Aufbau oder abgebrochen – kurz warten bzw. **↻ Neu verbinden** |
| Chat zeigt „Der Chat braucht einen KI-Agenten“ | Einstellungen → Verbindung zur KI → Übergabe „KI-Agent über ACP“ (oder Demo) → Speichern |
| Agent scheint nichts zu tun | Offene Freigaben/Rückfragen oben bzw. über dem Eingabefeld beantworten; im Entwicklermodus zeigt das Protokoll, woran er arbeitet, und **>_ CLI** die rohe Ausgabe jedes Agenten |
| Keine Ergebnis-Dateien | Freigabe-Regel prüfen (Entwicklermodus): „Alle Werkzeuge ablehnen“ verhindert das Schreiben; Rückgabe „Nur Dateien“ im Workflow? |
| Lauf steht im Verlauf als „⏳ Unterbrochen“ | PAGER wurde während eines Laufs beendet; Lauf neu starten (✎ Angaben anpassen) |
| „📋 Wartet auf Antwort“ im Verlauf | Übergabe an Copilot Chat nicht abgeschlossen – Doppelklick, Antwort einfügen |
| Datei „kein Textformat – bitte im Chat manuell anhängen“ | Bilder/gescannte PDFs lassen sich nicht einbetten; in Copilot Chat selbst anhängen (📂 Unterlagen-Ordner öffnen). Ein Agent liest sie direkt aus `eingaben/` |
| „Der Prompt ist sehr lang“ | Copilot Chat kürzt evtl. – weniger oder kleinere Dateien verwenden |
| Workflow erscheint nicht auf der Startseite | Datei fehlerhaft (Warnung oben auf der Startseite), Ordner nicht unter Ablage eingetragen, oder Beispiele ausgeblendet |
| Beispiel-Workflow lässt sich nicht ändern/löschen | Mitgelieferte Beispiele sind schreibgeschützt; Bearbeiten legt eine Kopie an; ausblenden unter Ablage → Beispiele |
| Skill wird nicht gefunden | Aufbau prüfen: Ordner mit `SKILL.md` oder `.md` mit YAML-Kopf (`---`, `name`, `description`, `---`); **↻ Neu einlesen** |
| Lesson wird vom Agenten nicht genutzt | Status „Bestätigt“? Geltungsbereich passend (Projekt = Workflow-Name)? **Abruftest** im Editor; Lessons Learned in den Einstellungen eingeschaltet? Nur bei „KI-Agent über ACP“ |
| „Feste Datei des Workflows nicht gefunden: …“ | Die Datei wurde verschoben/gelöscht oder liegt auf einem nicht verbundenen Laufwerk. Workflow bearbeiten → Allgemein → Feste Dateien (⚠️ markiert) neu hinzufügen. Der Lauf läuft ohne sie weiter |
| „… Teilen hat der Hilfs-Agent nicht geschrieben – PAGER hat sie aus dem extrahierten Text ergänzt.“ | Beim Zerlegen einer großen PDF fehlten Teile (Abbruch, Zeitlimit, Freigaben). Inhalt ist vollständig, aber Tabellen/Layout evtl. ungenauer. Freigaben prüfen (Agent muss Dateien schreiben dürfen) |
| Lange Wartezeit „Große PDF wird zerlegt …“ | Normal bei PDFs über 100 Seiten: ein Hilfs-Agent überträgt sie vollständig in Markdown. Abbrechen ist jederzeit möglich |
| Agent nutzt nicht das erwartete Modell | Workflow → Allgemein → KI-Modell prüfen (hat Vorrang vor den Einstellungen); bietet der Agent das Modell nicht an, nutzt er seinen Standard (im Entwicklermodus steht „Modell konnte nicht gesetzt werden“ im Protokoll) |
| Mausrad verstellt keine Zahlen mehr | So gewollt: Das Mausrad blättert immer die Seite. Werte per Tastatur oder Klick ändern |
| Zeitlimit fehlt in den Einstellungen | Nur im Entwicklermodus sichtbar (Einstellungen → Entwicklermodus) |
| Windows/macOS blockiert den Start | Programme sind nicht signiert – siehe `technik.md` |

## Häufige Fragen

**Warum fügt PAGER den Prompt nicht selbst in Copilot Chat ein?** Copilot Chat hat keine offizielle
Schnittstelle für Drittprogramme. PAGER nutzt Zwischenablage und Browser. Automatisch geht es über
„KI-Agent über ACP“.

**Was passiert, wenn ich die Übergabe unterbreche?** Der Lauf bleibt im Verlauf als „📋 Wartet auf
Antwort“. Doppelklick öffnet die Übergabe erneut und kopiert den Prompt wieder.

**Wie teilen wir Workflows im Team?** Gemeinsamen Ordner unter Einstellungen → Ablage → Geteilte
Ordner eintragen und im Editor als Speicherort wählen. Alle mit demselben Ordner sehen den Workflow.

**Kann ich Bilder oder gescannte PDFs verwenden?** Ja, ihr Inhalt wird aber nicht eingebettet. In
Copilot Chat hängt man sie selbst an; ein Agent liest sie direkt (Workflow: `eingaben/`, Chat: `anhaenge/`).

**Was ist der Unterschied zwischen Chat und Agent-Fenster?** Der **Chat** (Seitenleiste) ist frei und
unabhängig von Workflows. Ein **Agent-Fenster** ist ein Schritt in einem Workflow; seine Antworten
fließen über `{{ agent.<id>.antwort }}` in den Auftrag ein.

**Kann der Agent auf meinem Rechner Dateien ändern?** Er arbeitet im Arbeitsordner des Laufs bzw.
Chats mit seinen eigenen Werkzeugen. Was er ohne Rückfrage darf, regelt Einstellungen → Freigaben
(Entwicklermodus). Standard ist „Alles erlauben“.

**Wie probiere ich PAGER ohne KI aus?** Übergabe „Demo-Modus“ wählen und „Agent-Direktkontakt (Test)“
starten oder den Chat nutzen.

**Wie finde ich einen früheren Chat wieder?** Chat → **☰** (Verlauf) → Chat anklicken oder im Feld
„Chats durchsuchen …“ suchen. Weiterschreiben setzt den Chat fort.

**Warum heißen meine Ergebnis-Dateien anders als vom Agenten benannt?** PAGER benennt alle
zurückgegebenen Dateien einheitlich `<Workflow>_<Datum>_ATLai.<endung>`.

**Kann ich die Einführung wiederholen?** Ja: Einstellungen → PAGER einrichten → **Einführung wiederholen**.

**Gibt es eine englische Oberfläche, einen Installer oder Auto-Update?** Noch nicht (geplant).

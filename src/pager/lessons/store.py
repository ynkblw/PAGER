"""Datenbank der Lessons-Learned-Bibliothek (SQLite, Volltextsuche über FTS5).

Eine Datei (``<Datenordner>/lessons.db``), auf die PAGER und der MCP-Server „lessons“ gemeinsam
zugreifen. Jede Methode öffnet eine eigene, kurze Verbindung (WAL-Modus), so stören sich die beiden
Prozesse nicht.

Statuswechsel::

    lessons_capture ──► entwurf ──bestätigen──► bestaetigt ──► veraltet
                          │
                          └──verwerfen──► verworfen
    manuell (Editor) ─────────────────────► bestaetigt

Nur ``bestaetigt`` wird dem Agenten geliefert. Status ändert ausschließlich die Oberfläche.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import sqlite3
import uuid
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

STATUSES = {
    "entwurf": "Entwurf",
    "bestaetigt": "Bestätigt",
    "verworfen": "Verworfen",
    "veraltet": "Veraltet",
}
SOURCES = {
    "chat-agent": "Chat (vom Agenten erkannt)",
    "chat-hook": "Chat (automatisch erkannt)",
    "manuell": "Manuell angelegt",
}
SORTS = {
    "neueste": "Neueste zuerst",
    "haeufigste": "Häufigste Fehler",
    "angewendet": "Am häufigsten angewendet",
    "nie": "Nie angewendet",
}

TEXT_FIELDS = ("title", "situation", "wrong", "correct", "reason")
EXAMPLE_FIELDS = ("example_before", "example_after")
SCOPE_FIELDS = ("scope_project", "scope_module", "scope_tool")
REQUIRED = {"title": "Titel", "wrong": "Fehlannahme („nicht …“)", "correct": "Richtig („dann …“)"}
MAX_TEXT = 2000
MAX_EXAMPLE = 5000
MAX_EXCERPT = 20000
MAX_TAGS = 12
CONTEXT_LIMIT = 5  # höchstens so viele Lessons pro Abruf (Kontext schlank halten)

DUPLICATE_THRESHOLD = float(os.environ.get("PAGER_LESSONS_DUP_THRESHOLD") or 0.6)

_STOPWORDS = set("""
der die das den dem des ein eine einer eines einem einen und oder nicht kein keine ist sind wird werden
wurde mit von zu zum zur im in am an auf aus bei für fur als wie wenn dann weil dass es sie er wir ihr
man sich auch nur noch schon immer nie mehr sehr so bzw z b statt the a an of to and or is are be for
in on with not
""".split())


class LessonError(ValueError):
    """Ungültige Eingabe (Meldung für Nutzer bzw. Agent)."""


def _now() -> str:
    return dt.datetime.now().isoformat(timespec="seconds")


def _clean(value: Any, limit: int = MAX_TEXT) -> str | None:
    if value is None:
        return None
    text = str(value).replace("\r\n", "\n").strip()
    if not text:
        return None
    if len(text) > limit:
        raise LessonError(f"Text ist zu lang ({len(text)} Zeichen, höchstens {limit}).")
    return text


def _tokens(text: str) -> set[str]:
    words = re.findall(r"[\wäöüß]+", (text or "").lower())
    return {w for w in words if len(w) > 1 and w not in _STOPWORDS}


def similarity(a: str, b: str) -> float:
    """Ähnlichkeit zweier Texte (Jaccard über Wörter ohne Füllwörter), 0 … 1."""
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def filetypes_from(files: Iterable[str]) -> list[str]:
    """``["src/a.scl", "b.XML"]`` → ``["*.scl", "*.xml"]``."""
    out: dict[str, None] = {}
    for f in files or []:
        suffix = Path(str(f)).suffix.lower()
        if suffix:
            out[f"*{suffix}"] = None
    return list(out)


def _norm_filetypes(value: Any) -> list[str]:
    if isinstance(value, str):
        value = re.split(r"[,;\s]+", value)
    out: dict[str, None] = {}
    for item in value or []:
        item = str(item).strip().lower()
        if not item:
            continue
        if not item.startswith("*"):
            item = "*" + (item if item.startswith(".") else "." + item)
        out[item] = None
    return list(out)


def _norm_tags(value: Any) -> list[str]:
    if isinstance(value, str):
        value = value.split(",")
    out: dict[str, None] = {}
    for item in value or []:
        tag = " ".join(str(item).split()).strip().lstrip("#")
        if tag:
            out[tag[:40]] = None
    return list(out)[:MAX_TAGS]


@dataclass
class Lesson:
    id: str
    title: str
    wrong: str
    correct: str
    situation: str | None = None
    reason: str | None = None
    example_before: str | None = None
    example_after: str | None = None
    example_lang: str | None = None
    scope_project: str | None = None
    scope_module: str | None = None
    scope_tool: str | None = None
    scope_filetypes: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    status: str = "entwurf"
    source: str = "manuell"
    corrected_by: str | None = None
    confidence: float | None = None
    occurrence_count: int = 1
    applied_count: int = 0
    last_applied_at: str | None = None
    supersedes_id: str | None = None
    recurred_at: str | None = None  # Fehler trat trotz bestätigter Lesson erneut auf
    created_at: str = ""
    updated_at: str = ""

    @property
    def status_label(self) -> str:
        return STATUSES.get(self.status, self.status)

    @property
    def source_label(self) -> str:
        return SOURCES.get(self.source, self.source)

    def to_agent(self) -> dict[str, Any]:
        """Was der Agent sieht (ohne Verwaltungsfelder)."""
        keys = ("id", "title", "situation", "correct", "wrong", "reason", "example_before", "example_after",
                "example_lang")
        return {k: getattr(self, k) for k in keys if getattr(self, k)}


def format_compact(lesson: Lesson, with_examples: bool = True) -> str:
    """Ein Block pro Lesson für den Kontext des Agenten:
    ``[Lesson <id>] Wenn … → richtig: … (nicht: …) – Grund: …``"""
    parts = [f"[Lesson {lesson.id[:8]}] {lesson.title}"]
    rule = f"Wenn {lesson.situation.rstrip('.')} → " if lesson.situation else "→ "
    rule += f"richtig: {lesson.correct} (nicht: {lesson.wrong})"
    if lesson.reason:
        rule += f" – Grund: {lesson.reason}"
    parts.append(rule)
    short = lambda t: t and len(t) <= 600  # noqa: E731 – lange Beispiele nicht in den Kontext
    if with_examples and short(lesson.example_before) and short(lesson.example_after):
        lang = lesson.example_lang or ""
        parts.append(f"Vorher (falsch):\n```{lang}\n{lesson.example_before}\n```\n"
                     f"Nachher (richtig):\n```{lang}\n{lesson.example_after}\n```")
    return "\n".join(parts)


_SCHEMA = """
CREATE TABLE IF NOT EXISTS lessons (
  id                TEXT PRIMARY KEY,
  title             TEXT NOT NULL,
  situation         TEXT,
  wrong             TEXT NOT NULL,
  correct           TEXT NOT NULL,
  reason            TEXT,
  example_before    TEXT,
  example_after     TEXT,
  example_lang      TEXT,
  scope_project     TEXT,
  scope_module      TEXT,
  scope_tool        TEXT,
  scope_filetypes   TEXT,
  status            TEXT NOT NULL DEFAULT 'entwurf'
                    CHECK (status IN ('entwurf','bestaetigt','verworfen','veraltet')),
  source            TEXT NOT NULL CHECK (source IN ('chat-agent','chat-hook','manuell')),
  corrected_by      TEXT,
  confidence        REAL,
  occurrence_count  INTEGER NOT NULL DEFAULT 1,
  applied_count     INTEGER NOT NULL DEFAULT 0,
  last_applied_at   TEXT,
  supersedes_id     TEXT REFERENCES lessons(id) ON DELETE SET NULL,
  recurred_at       TEXT,
  created_at        TEXT NOT NULL,
  updated_at        TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS lesson_tags (
  lesson_id TEXT NOT NULL REFERENCES lessons(id) ON DELETE CASCADE,
  tag       TEXT NOT NULL,
  PRIMARY KEY (lesson_id, tag)
);
CREATE TABLE IF NOT EXISTS lesson_occurrences (
  id          TEXT PRIMARY KEY,
  lesson_id   TEXT NOT NULL REFERENCES lessons(id) ON DELETE CASCADE,
  session_id  TEXT,
  message_id  TEXT,
  excerpt     TEXT,
  created_at  TEXT NOT NULL,
  UNIQUE (session_id, message_id)
);
CREATE INDEX IF NOT EXISTS lessons_status ON lessons(status);
"""

_FTS = """
CREATE VIRTUAL TABLE IF NOT EXISTS lessons_fts USING fts5(
  title, situation, wrong, correct, reason, content='lessons', content_rowid='rowid',
  tokenize='unicode61 remove_diacritics 2'
);
CREATE TRIGGER IF NOT EXISTS lessons_ai AFTER INSERT ON lessons BEGIN
  INSERT INTO lessons_fts(rowid, title, situation, wrong, correct, reason)
  VALUES (new.rowid, new.title, new.situation, new.wrong, new.correct, new.reason);
END;
CREATE TRIGGER IF NOT EXISTS lessons_ad AFTER DELETE ON lessons BEGIN
  INSERT INTO lessons_fts(lessons_fts, rowid, title, situation, wrong, correct, reason)
  VALUES ('delete', old.rowid, old.title, old.situation, old.wrong, old.correct, old.reason);
END;
CREATE TRIGGER IF NOT EXISTS lessons_au AFTER UPDATE ON lessons BEGIN
  INSERT INTO lessons_fts(lessons_fts, rowid, title, situation, wrong, correct, reason)
  VALUES ('delete', old.rowid, old.title, old.situation, old.wrong, old.correct, old.reason);
  INSERT INTO lessons_fts(rowid, title, situation, wrong, correct, reason)
  VALUES (new.rowid, new.title, new.situation, new.wrong, new.correct, new.reason);
END;
"""


class LessonStore:
    def __init__(self, path: Path | str):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.fts = False
        with self._db() as db:
            db.executescript(_SCHEMA)
            try:
                db.executescript(_FTS)
                self.fts = True
            except sqlite3.OperationalError:  # SQLite ohne FTS5 → Suche per LIKE
                self.fts = False

    # ------------------------------------------------------------------
    @contextmanager
    def _db(self) -> Iterator[sqlite3.Connection]:
        db = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA foreign_keys = ON")
            db.execute("PRAGMA journal_mode = WAL")
            db.execute("BEGIN IMMEDIATE")
            try:
                yield db
            except BaseException:
                if db.in_transaction:
                    db.execute("ROLLBACK")
                raise
            else:
                if db.in_transaction:  # executescript() schließt die Transaktion selbst ab
                    db.execute("COMMIT")
        finally:
            db.close()

    def _row(self, db: sqlite3.Connection, row: sqlite3.Row) -> Lesson:
        data = dict(row)
        data.pop("rank", None)
        data["scope_filetypes"] = json.loads(data.get("scope_filetypes") or "[]")
        data["tags"] = [r["tag"] for r in db.execute(
            "SELECT tag FROM lesson_tags WHERE lesson_id = ? ORDER BY tag COLLATE NOCASE", (data["id"],))]
        return Lesson(**data)

    def _get(self, db: sqlite3.Connection, lesson_id: str) -> Lesson | None:
        row = db.execute("SELECT * FROM lessons WHERE id = ?", (lesson_id,)).fetchone()
        if row is None and lesson_id and len(lesson_id) >= 6:  # Kurz-ID aus dem Kontext des Agenten
            rows = db.execute("SELECT * FROM lessons WHERE id LIKE ?", (lesson_id + "%",)).fetchall()
            row = rows[0] if len(rows) == 1 else None
        return self._row(db, row) if row else None

    # ---- Felder prüfen --------------------------------------------------
    @staticmethod
    def _fields(data: dict[str, Any], partial: bool = False) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for key in TEXT_FIELDS + SCOPE_FIELDS + ("corrected_by",):
            if key in data or not partial:
                try:
                    out[key] = _clean(data.get(key))
                except LessonError as exc:
                    raise LessonError(f"{REQUIRED.get(key, key)}: {exc}") from None
        for key in EXAMPLE_FIELDS:
            if key in data or not partial:
                try:
                    out[key] = _clean(data.get(key), MAX_EXAMPLE)
                except LessonError as exc:
                    raise LessonError(f"Beispiel: {exc}") from None
        if "example_lang" in data or not partial:
            out["example_lang"] = _clean(data.get("example_lang"), 40)
        if "scope_filetypes" in data or not partial:
            out["scope_filetypes"] = json.dumps(_norm_filetypes(data.get("scope_filetypes")))
        if "confidence" in data and data["confidence"] is not None:
            try:
                out["confidence"] = max(0.0, min(1.0, float(data["confidence"])))
            except (TypeError, ValueError):
                raise LessonError("confidence muss eine Zahl zwischen 0 und 1 sein.") from None
        if "supersedes_id" in data or not partial:
            out["supersedes_id"] = _clean(data.get("supersedes_id"), 64)
        for key, name in REQUIRED.items():
            if key in out and not out[key]:
                raise LessonError(f"{name} fehlt.")
        return out

    def _set_tags(self, db: sqlite3.Connection, lesson_id: str, tags: Any) -> None:
        db.execute("DELETE FROM lesson_tags WHERE lesson_id = ?", (lesson_id,))
        db.executemany("INSERT INTO lesson_tags(lesson_id, tag) VALUES (?, ?)",
                       [(lesson_id, t) for t in _norm_tags(tags)])

    def _supersede(self, db: sqlite3.Connection, new_id: str, old_id: str | None) -> None:
        if not old_id:
            return
        if old_id == new_id:
            raise LessonError("Eine Lesson kann sich nicht selbst ersetzen.")
        old = self._get(db, old_id)
        if old is None:
            raise LessonError("Die ersetzte Lesson gibt es nicht mehr.")
        db.execute("UPDATE lessons SET supersedes_id = ? WHERE id = ?", (old.id, new_id))
        db.execute("UPDATE lessons SET status = 'veraltet', updated_at = ? WHERE id = ?", (_now(), old.id))

    # ---- Anlegen / Bearbeiten ---------------------------------------------
    def _insert(self, db: sqlite3.Connection, data: dict[str, Any], status: str, source: str) -> str:
        values = self._fields(data)
        supersedes = values.pop("supersedes_id", None)
        lesson_id = str(uuid.uuid4())
        now = _now()
        values.update(id=lesson_id, status=status, source=source, created_at=now, updated_at=now)
        if "confidence" not in values:
            values["confidence"] = None
        cols = ", ".join(values)
        db.execute(f"INSERT INTO lessons ({cols}) VALUES ({', '.join('?' * len(values))})", list(values.values()))
        self._set_tags(db, lesson_id, data.get("tags"))
        self._supersede(db, lesson_id, supersedes)
        return lesson_id

    def create(self, data: dict[str, Any], *, source: str = "manuell", status: str | None = None) -> Lesson:
        """Neue Lesson. Manuell angelegte starten bestätigt, alle anderen als Entwurf."""
        status = status or ("bestaetigt" if source == "manuell" else "entwurf")
        if status not in STATUSES or source not in SOURCES:
            raise LessonError("Ungültiger Status oder Quelle.")
        with self._db() as db:
            lesson_id = self._insert(db, data, status, source)
            return self._get(db, lesson_id)

    def update(self, lesson_id: str, data: dict[str, Any]) -> Lesson:
        """Inhalt ändern (nicht den Status). Eine Bearbeitung quittiert auch „erneut aufgetreten“."""
        with self._db() as db:
            lesson = self._get(db, lesson_id)
            if lesson is None:
                raise LessonError("Lesson nicht gefunden.")
            values = self._fields(data, partial=True)
            supersedes = values.pop("supersedes_id", "__keep__")
            values.update(updated_at=_now(), recurred_at=None)
            sets = ", ".join(f"{k} = ?" for k in values)
            db.execute(f"UPDATE lessons SET {sets} WHERE id = ?", [*values.values(), lesson.id])
            if "tags" in data:
                self._set_tags(db, lesson.id, data["tags"])
            if supersedes != "__keep__":
                if supersedes and supersedes != lesson.supersedes_id:
                    self._supersede(db, lesson.id, supersedes)
                elif not supersedes:
                    db.execute("UPDATE lessons SET supersedes_id = NULL WHERE id = ?", (lesson.id,))
            return self._get(db, lesson.id)

    def set_status(self, lesson_id: str, status: str) -> Lesson:
        if status not in STATUSES:
            raise LessonError(f"Unbekannter Status: {status}")
        with self._db() as db:
            lesson = self._get(db, lesson_id)
            if lesson is None:
                raise LessonError("Lesson nicht gefunden.")
            extra = ", recurred_at = NULL" if status != "bestaetigt" else ""
            db.execute(f"UPDATE lessons SET status = ?, updated_at = ?{extra} WHERE id = ?",
                       (status, _now(), lesson.id))
            return self._get(db, lesson.id)

    def confirm(self, lesson_id: str) -> Lesson:
        return self.set_status(lesson_id, "bestaetigt")

    def reject(self, lesson_id: str) -> Lesson:
        return self.set_status(lesson_id, "verworfen")

    def acknowledge(self, lesson_id: str) -> None:
        """Hinweis „trotz Lesson erneut aufgetreten“ ausblenden."""
        with self._db() as db:
            db.execute("UPDATE lessons SET recurred_at = NULL WHERE id = ?", (lesson_id,))

    def delete(self, lesson_id: str) -> None:
        with self._db() as db:
            db.execute("DELETE FROM lessons WHERE id = ?", (lesson_id,))

    def merge_into(self, source_id: str, target_id: str) -> Lesson:
        """Führt einen (doppelten) Eintrag mit einer vorhandenen Lesson zusammen: Vorkommen, Tags und
        Zähler wandern zur Ziel-Lesson, der Eintrag selbst wird gelöscht."""
        if source_id == target_id:
            raise LessonError("Eine Lesson lässt sich nicht mit sich selbst zusammenführen.")
        with self._db() as db:
            src, dst = self._get(db, source_id), self._get(db, target_id)
            if src is None or dst is None:
                raise LessonError("Lesson nicht gefunden.")
            db.execute("UPDATE lesson_occurrences SET lesson_id = ? WHERE lesson_id = ?", (dst.id, src.id))
            db.execute("UPDATE lessons SET occurrence_count = occurrence_count + ?, "
                       "applied_count = applied_count + ?, updated_at = ? WHERE id = ?",
                       (src.occurrence_count, src.applied_count, _now(), dst.id))
            self._set_tags(db, dst.id, dst.tags + src.tags)
            db.execute("UPDATE lessons SET supersedes_id = ? WHERE supersedes_id = ?", (dst.id, src.id))
            db.execute("DELETE FROM lessons WHERE id = ?", (src.id,))
            return self._get(db, dst.id)

    # ---- Lesen ----------------------------------------------------------
    def get(self, lesson_id: str) -> Lesson | None:
        with self._db() as db:
            return self._get(db, lesson_id)

    def list(self, status: str | Iterable[str] | None = None, *, project: str | None = None,
             tag: str | None = None, query: str = "", sort: str = "neueste") -> list[Lesson]:
        statuses = [status] if isinstance(status, str) else list(status or [])
        where, args = [], []
        if statuses:
            where.append(f"l.status IN ({', '.join('?' * len(statuses))})")
            args += statuses
        if project:
            where.append("l.scope_project = ? COLLATE NOCASE")
            args.append(project)
        if tag:
            where.append("l.id IN (SELECT lesson_id FROM lesson_tags WHERE tag = ? COLLATE NOCASE)")
            args.append(tag)
        order = {
            "haeufigste": "l.occurrence_count DESC, l.updated_at DESC",
            "angewendet": "l.applied_count DESC, l.updated_at DESC",
            "nie": "l.applied_count ASC, l.created_at ASC",
        }.get(sort, "l.updated_at DESC")
        if sort == "nie":
            where.append("l.applied_count = 0")
        with self._db() as db:
            if query.strip():
                ids = self._match(db, query, limit=500)
                if not ids:
                    return []
                where.append(f"l.id IN ({', '.join('?' * len(ids))})")
                args += ids
            sql = "SELECT l.* FROM lessons l" + (f" WHERE {' AND '.join(where)}" if where else "")
            rows = db.execute(f"{sql} ORDER BY {order}", args).fetchall()
            return [self._row(db, r) for r in rows]

    def counts(self) -> dict[str, int]:
        with self._db() as db:
            out = {s: 0 for s in STATUSES}
            for row in db.execute("SELECT status, COUNT(*) n FROM lessons GROUP BY status"):
                out[row["status"]] = row["n"]
            out["erneut"] = db.execute(
                "SELECT COUNT(*) FROM lessons WHERE recurred_at IS NOT NULL AND status = 'bestaetigt'").fetchone()[0]
            return out

    def signature(self) -> tuple:
        """Ändert sich bei jeder Änderung an der Bibliothek (für das Nachladen der Oberfläche)."""
        with self._db() as db:
            row = db.execute("SELECT COUNT(*), MAX(updated_at), COALESCE(SUM(occurrence_count), 0), "
                             "COALESCE(SUM(applied_count), 0) FROM lessons").fetchone()
            return tuple(row)

    def scope_values(self) -> dict[str, list[str]]:
        """Vorhandene Projekte, Module, Werkzeuge und Tags (für die Autovervollständigung)."""
        with self._db() as db:
            out = {}
            for key in SCOPE_FIELDS:
                out[key] = [r[0] for r in db.execute(
                    f"SELECT DISTINCT {key} FROM lessons WHERE {key} IS NOT NULL ORDER BY {key} COLLATE NOCASE")]
            out["tags"] = [r[0] for r in db.execute(
                "SELECT DISTINCT tag FROM lesson_tags ORDER BY tag COLLATE NOCASE")]
            return out

    def occurrences(self, lesson_id: str) -> list[dict[str, Any]]:
        with self._db() as db:
            return [dict(r) for r in db.execute(
                "SELECT * FROM lesson_occurrences WHERE lesson_id = ? ORDER BY created_at DESC", (lesson_id,))]

    # ---- Suche ----------------------------------------------------------
    def _match(self, db: sqlite3.Connection, query: str, limit: int) -> list[str]:
        """IDs passend zu ``query``, beste zuerst (FTS5/BM25, sonst einfache Wortsuche)."""
        words = sorted(_tokens(query), key=len, reverse=True)[:12]
        if not words:
            return []
        if self.fts:
            expr = " OR ".join(f'"{w}"*' for w in words)
            try:
                rows = db.execute(
                    "SELECT l.id FROM lessons_fts f JOIN lessons l ON l.rowid = f.rowid "
                    "WHERE lessons_fts MATCH ? ORDER BY bm25(lessons_fts, 4.0, 2.0, 1.0, 2.0, 1.0) LIMIT ?",
                    (expr, limit)).fetchall()
                return [r["id"] for r in rows]
            except sqlite3.OperationalError:
                pass
        scored = []
        for row in db.execute("SELECT id, title, situation, wrong, correct, reason FROM lessons"):
            text = " ".join(filter(None, (row["title"], row["situation"], row["wrong"], row["correct"],
                                          row["reason"]))).lower()
            hits = sum(1 for w in words if w in text) + sum(1 for w in words if w in (row["title"] or "").lower())
            if hits:
                scored.append((hits, row["id"]))
        scored.sort(key=lambda x: -x[0])
        return [i for _, i in scored[:limit]]

    def _search(self, db: sqlite3.Connection, query: str, project: str | None, k: int,
                include_drafts: bool) -> list[Lesson]:
        allowed = ("bestaetigt", "entwurf") if include_drafts else ("bestaetigt",)
        out = []
        for lesson_id in self._match(db, query, limit=200):
            lesson = self._get(db, lesson_id)
            if lesson is None or lesson.status not in allowed:
                continue
            if project and lesson.scope_project and lesson.scope_project.lower() != project.lower():
                continue
            out.append(lesson)
            if len(out) >= k:
                break
        return out

    def search(self, query: str, *, project: str | None = None, k: int = CONTEXT_LIMIT,
               include_drafts: bool = False) -> list[Lesson]:
        """Volltextsuche. Für den Agenten nur bestätigte Lessons, die Oberfläche kann Entwürfe einschließen."""
        k = max(1, min(int(k or CONTEXT_LIMIT), 10))
        with self._db() as db:
            return self._search(db, query, project, k, include_drafts)

    def retrieval_test(self, query: str, draft: dict[str, Any], lesson_id: str | None = None, *,
                       project: str | None = None, k: int = 10) -> tuple[int | None, list[Lesson]]:
        """Abruftest im Editor: Auf welchem Rang fände der Agent diese Lesson (mit den *ungespeicherten*
        Feldern aus ``draft``)? Die Änderung wird nur probeweise geschrieben und wieder verworfen.

        Liefert (Rang ab 1 oder ``None``, Trefferliste)."""

        class _Rollback(Exception):
            pass

        result: tuple[int | None, list[Lesson]] = (None, [])
        try:
            with self._db() as db:
                values = self._fields(draft)
                values.pop("supersedes_id", None)
                if lesson_id and self._get(db, lesson_id):
                    sets = ", ".join(f"{key} = ?" for key in values)
                    db.execute(f"UPDATE lessons SET {sets}, status = 'bestaetigt' WHERE id = ?",
                               [*values.values(), lesson_id])
                    target = lesson_id
                else:
                    target = self._insert(db, draft, "bestaetigt", "manuell")
                hits = self._search(db, query, project, k, include_drafts=True)
                rank = next((i + 1 for i, h in enumerate(hits) if h.id == target), None)
                result = (rank, hits)
                raise _Rollback
        except _Rollback:
            pass
        return result

    def for_context(self, *, project: str | None = None, module: str | None = None, tool: str | None = None,
                    files: Iterable[str] | None = None, limit: int = CONTEXT_LIMIT) -> list[Lesson]:
        """Die relevantesten bestätigten Lessons für einen Arbeitskontext.

        Eine Lesson passt, wenn jede Scope-Angabe, die sie *und* der Kontext haben, übereinstimmt.
        Sortierung: genauerer Scope vor allgemeinerem → angewendet/aufgetreten → Aktualität."""
        limit = max(1, min(int(limit or CONTEXT_LIMIT), CONTEXT_LIMIT))
        kinds = set(filetypes_from(files or []))
        ctx = {"scope_project": project, "scope_module": module, "scope_tool": tool}
        ranked = []
        with self._db() as db:
            rows = db.execute("SELECT * FROM lessons WHERE status = 'bestaetigt'").fetchall()
            for row in rows:
                lesson = self._row(db, row)
                score, fits = 0, True
                for key, weight in (("scope_project", 8), ("scope_module", 4), ("scope_tool", 2)):
                    mine, theirs = getattr(lesson, key), ctx[key]
                    if mine and theirs:
                        if mine.lower() != str(theirs).lower():
                            fits = False
                            break
                        score += weight
                if fits and lesson.scope_filetypes and kinds:
                    if not kinds & set(lesson.scope_filetypes):
                        fits = False
                    else:
                        score += 2
                if fits:
                    ranked.append((score, lesson.applied_count + lesson.occurrence_count, lesson.updated_at, lesson))
        ranked.sort(key=lambda x: (x[0], x[1], x[2]), reverse=True)
        return [x[3] for x in ranked[:limit]]

    def mark_applied(self, lesson_id: str, session_id: str | None = None) -> Lesson | None:
        with self._db() as db:
            lesson = self._get(db, lesson_id)
            if lesson is None or lesson.status != "bestaetigt":
                return None
            db.execute("UPDATE lessons SET applied_count = applied_count + 1, last_applied_at = ? WHERE id = ?",
                       (_now(), lesson.id))
            return self._get(db, lesson.id)

    # ---- Erfassen aus dem Chat --------------------------------------------
    def capture(self, lesson: dict[str, Any], excerpt: list[dict[str, Any]] | str | None = None,
                context: dict[str, Any] | None = None, *, source: str = "chat-agent",
                auto_confirm: float | None = None) -> dict[str, Any]:
        """Korrektur aus dem Chat erfassen: Entwurf anlegen oder mit einem vorhandenen Eintrag zusammenführen.

        * Idempotent über ``(session_id, message_id)`` – Agent und Hook erzeugen keine Doppel.
        * Ähnliche Lesson mit passendem Projekt → ``merged`` (``occurrence_count`` + 1). War sie
          bereits bestätigt, wird sie als „trotz Lesson erneut aufgetreten“ markiert.
        * Sonst neuer Entwurf (oder bestätigt, wenn ``auto_confirm`` gesetzt und die Konfidenz darüber liegt).
        """
        context = dict(context or {})
        excerpt_text = _excerpt_text(excerpt)
        if len(excerpt_text) > MAX_EXCERPT:
            excerpt_text = excerpt_text[-MAX_EXCERPT:]
        session_id = _clean(context.get("session_id"), 200)
        message_id = _clean(context.get("message_id"), 200) or _message_id(excerpt, excerpt_text)

        data = dict(lesson)
        for key, ctx_key in (("scope_project", "project"), ("scope_module", "module"), ("scope_tool", "tool")):
            if not data.get(key) and context.get(ctx_key):
                data[key] = context[ctx_key]
        if not data.get("scope_filetypes") and context.get("files"):
            data["scope_filetypes"] = filetypes_from(context["files"])
        values = self._fields(data)  # prüft Pflichtfelder und Längen

        with self._db() as db:
            if session_id or message_id:
                row = db.execute("SELECT lesson_id FROM lesson_occurrences WHERE session_id IS ? AND message_id IS ?",
                                 (session_id, message_id)).fetchone()
                if row:
                    existing = self._get(db, row["lesson_id"])
                    return _capture_result("ignored", existing, "Diese Korrektur wurde bereits erfasst.")

            duplicate = self._find_duplicate(db, values)
            if duplicate is not None:
                recurred = ", recurred_at = ?" if duplicate.status == "bestaetigt" else ""
                args = [_now()] + ([_now()] if recurred else []) + [duplicate.id]
                db.execute(f"UPDATE lessons SET occurrence_count = occurrence_count + 1, updated_at = ?{recurred} "
                           "WHERE id = ?", args)
                self._set_tags(db, duplicate.id, duplicate.tags + _norm_tags(data.get("tags")))
                self._add_occurrence(db, duplicate.id, session_id, message_id, excerpt_text)
                merged = self._get(db, duplicate.id)
                note = ("Gleicher Fehler trotz bestätigter Lesson erneut aufgetreten – sie wird in PAGER "
                        "zur Überarbeitung markiert." if duplicate.status == "bestaetigt" else
                        "Zu einem vorhandenen Entwurf hinzugefügt.")
                return _capture_result("merged", merged, note)

            confidence = values.get("confidence")
            status = "entwurf"
            if auto_confirm is not None and confidence is not None and confidence >= auto_confirm:
                status = "bestaetigt"
            lesson_id = self._insert(db, data, status, source)
            self._add_occurrence(db, lesson_id, session_id, message_id, excerpt_text)
            created = self._get(db, lesson_id)
            note = ("Als Entwurf gespeichert. Der Nutzer prüft und bestätigt ihn in PAGER."
                    if status == "entwurf" else "Automatisch bestätigt (hohe Konfidenz).")
            return _capture_result("created", created, note)

    def _find_duplicate(self, db: sqlite3.Connection, values: dict[str, Any]) -> Lesson | None:
        probe = f"{values['title']} {values['correct']}"
        best, best_score = None, DUPLICATE_THRESHOLD
        for row in db.execute("SELECT * FROM lessons WHERE status IN ('entwurf', 'bestaetigt')"):
            project = values.get("scope_project")
            if project and row["scope_project"] and row["scope_project"].lower() != project.lower():
                continue
            score = max(similarity(probe, f"{row['title']} {row['correct']}"),
                        similarity(values["title"], row["title"]))
            if score >= best_score:
                best, best_score = row, score
        return self._row(db, best) if best is not None else None

    @staticmethod
    def _add_occurrence(db: sqlite3.Connection, lesson_id: str, session_id: str | None, message_id: str | None,
                        excerpt: str) -> None:
        db.execute("INSERT OR IGNORE INTO lesson_occurrences(id, lesson_id, session_id, message_id, excerpt, "
                   "created_at) VALUES (?, ?, ?, ?, ?, ?)",
                   (str(uuid.uuid4()), lesson_id, session_id, message_id, excerpt or None, _now()))

    # ---- Statistik --------------------------------------------------------
    def stats(self) -> dict[str, Any]:
        with self._db() as db:
            one = lambda sql: db.execute(sql).fetchone()[0]  # noqa: E731
            return {
                "counts": {r["status"]: r["n"] for r in db.execute(
                    "SELECT status, COUNT(*) n FROM lessons GROUP BY status")},
                "applied_total": one("SELECT COALESCE(SUM(applied_count), 0) FROM lessons"),
                "never_applied": one("SELECT COUNT(*) FROM lessons WHERE status = 'bestaetigt' AND applied_count = 0"),
                "recurred": one("SELECT COUNT(*) FROM lessons WHERE recurred_at IS NOT NULL"),
                "top_tags": [(r["tag"], r["n"]) for r in db.execute(
                    "SELECT tag, COUNT(*) n FROM lesson_tags GROUP BY tag ORDER BY n DESC LIMIT 8")],
            }


def _excerpt_text(excerpt: list[dict[str, Any]] | str | None) -> str:
    if not excerpt:
        return ""
    if isinstance(excerpt, str):
        return excerpt.strip()
    lines = []
    for msg in excerpt:
        if not isinstance(msg, dict):
            continue
        role = {"user": "Nutzer", "assistant": "Agent"}.get(str(msg.get("role")), str(msg.get("role") or "?"))
        lines.append(f"**{role}:** {str(msg.get('content') or '').strip()}")
    return "\n\n".join(lines)


def _message_id(excerpt: Any, text: str) -> str | None:
    """Ohne Nachrichten-ID: Prüfsumme der letzten Nutzernachricht (sonst des ganzen Ausschnitts)."""
    last = ""
    if isinstance(excerpt, list):
        users = [m for m in excerpt if isinstance(m, dict) and m.get("role") == "user"]
        if users:
            last = str(users[-1].get("content") or "")
    last = last or text
    if not last.strip():
        return None
    return "h:" + hashlib.sha1(" ".join(last.split()).encode("utf-8")).hexdigest()[:16]


def _capture_result(action: str, lesson: Lesson | None, note: str) -> dict[str, Any]:
    out: dict[str, Any] = {"action": action, "note": note}
    if lesson is not None:
        out.update(lesson_id=lesson.id, status=lesson.status, title=lesson.title, confidence=lesson.confidence,
                   occurrence_count=lesson.occurrence_count)
    return out


def default_path() -> Path:
    if env := os.environ.get("PAGER_LESSONS_DB"):
        return Path(env)
    from pager.config import data_dir

    return data_dir() / "lessons.db"


_default: LessonStore | None = None


def default_store() -> LessonStore:
    global _default
    path = default_path()
    if _default is None or _default.path != path:
        _default = LessonStore(path)
    return _default

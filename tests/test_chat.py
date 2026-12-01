"""Chat-Seite: freier Chat mit dem (Demo-)Agenten, Anhänge, Rückfragen, Arbeitsordner."""

import os
import time

import pytest

from pager.config import Settings
from pager.core.chat import ATTACH_DIR, ChatWorkspace, compose_prompt


def test_chat_workspace_provision_and_attachments(tmp_path):
    ws = ChatWorkspace.create(tmp_path)
    assert ws.provision(lessons=True) == []
    assert (ws.root / ".claude" / "skills" / "pager-hilfe" / "SKILL.md").is_file()
    assert (ws.root / ".claude" / "skills" / "lessons-learned" / "SKILL.md").is_file()
    claude = (ws.root / ".claude" / "CLAUDE.md").read_text(encoding="utf-8")
    assert "pager-hilfe" in claude and "lessons_capture" in claude  # Chat- und Lessons-Abschnitt
    src = tmp_path / "angebot.txt"
    src.write_text("x", encoding="utf-8")
    assert ws.add_attachments([src, src, tmp_path / "fehlt.pdf"]) == [f"{ATTACH_DIR}/angebot.txt",
                                                                     f"{ATTACH_DIR}/angebot_2.txt"]
    prompt = compose_prompt("Bitte prüfen", [f"{ATTACH_DIR}/angebot.txt"])
    assert prompt.startswith("Bitte prüfen") and "`anhaenge/angebot.txt`" in prompt
    assert compose_prompt("  Hallo ", []) == "Hallo"


@pytest.fixture
def chat(tmp_path, monkeypatch):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    monkeypatch.setenv("PAGER_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("PAGER_LESSONS_DB", str(tmp_path / "data" / "lessons.db"))
    from PySide6.QtWidgets import QApplication

    from pager.ui import theme
    from pager.ui.pages.chat import ChatPage

    app = QApplication.instance() or QApplication([])
    theme.apply(app)
    page = ChatPage(Settings(backend="demo"))
    page.resize(1000, 800)
    yield page, app
    page.shutdown()


def _wait(app, cond, timeout=10.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.02)
    return False


def test_chat_sends_message_with_attachment_and_gets_reply(chat, tmp_path):
    from pager.ui.pages.chat import AssistantMessage, UserMessage

    page, app = chat
    page.show()
    assert _wait(app, lambda: page.session is not None and page.session.ready)
    doc = tmp_path / "notiz.md"
    doc.write_text("Inhalt", encoding="utf-8")
    page.composer.input.setPlainText("Hallo PAGER")
    page.composer.add_files([str(doc)])
    assert not page.composer.chips_host.isHidden()
    page.send()
    assert page.composer.input.toPlainText() == "" and page.composer.files == []
    assert page.composer.busy
    widgets = [page.messages.itemAt(i).widget() for i in range(page.messages.count())]
    assert any(isinstance(w, UserMessage) for w in widgets)
    assert _wait(app, lambda: page.current is None and not page.composer.busy)
    reply = [w for w in (page.messages.itemAt(i).widget() for i in range(page.messages.count()))
             if isinstance(w, AssistantMessage)][-1]
    assert "Demo-Antwort" in reply.text and "anhaenge/notiz.md" in reply.text
    assert (page.ws.root / ATTACH_DIR / "notiz.md").is_file()
    assert "Hallo PAGER" in (page.ws.root / "chat.md").read_text(encoding="utf-8")
    assert not reply.foot.isHidden()  # „Kopieren“ unter der fertigen Antwort


def test_chat_question_and_new_chat(chat):
    page, app = chat
    page.show()
    assert _wait(app, lambda: page.session is not None and page.session.ready)
    page.composer.input.setPlainText("Bitte eine /frage stellen")
    page.send()
    assert _wait(app, lambda: page.question.request is not None)
    assert not page.question.isHidden()
    page.question.request.accept({"question_0": "Grün"})
    assert _wait(app, lambda: not page.composer.busy)
    first = page.ws.root
    page.new_chat()
    assert page.welcome is not None and (page.ws is None or page.ws.root != first)


def test_chat_without_agent_shows_hint(tmp_path, monkeypatch):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    monkeypatch.setenv("PAGER_DATA_DIR", str(tmp_path))
    from PySide6.QtWidgets import QApplication

    from pager.ui.pages.chat import ChatPage

    _app = QApplication.instance() or QApplication([])
    page = ChatPage(Settings(backend="chat"))
    page.show()
    assert page.stack.currentWidget() is page.unavailable and page.session is None
    page.close()

"""Interface hors écran avec un faux service de compte (Supabase n'est pas joignable dans les tests)."""
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from footprog_desktop.models.dataset import Dataset
from footprog_desktop.viewmodels.session import SessionViewModel
from footprog_desktop.views.main_window import MainWindow
from footprog_desktop.views.theme import QSS


class FakeAuth:
    def __init__(self):
        self.email = None

    def user_email(self):
        return self.email

    def send_code(self, email):
        pass

    def verify_code(self, email, code):
        if code != "123456":
            raise RuntimeError("Code invalide ou expiré : redemande un code")
        self.email = email
        return email

    def sign_out(self):
        self.email = None


class FakeSource:
    def load(self):
        return Dataset.from_rows({"workouts": [{"id": 1, "date": "2026-11-29", "category": "match", "title": "Match", "duration_min": 90, "rpe": 7}]}, "compte test")


@pytest.fixture(scope="module")
def app():
    a = QApplication.instance() or QApplication([])
    a.setStyleSheet(QSS)
    return a


def wait(app, cond, ms=5000):
    from PySide6.QtCore import QElapsedTimer
    t = QElapsedTimer()
    t.start()
    while not cond() and t.elapsed() < ms:
        app.processEvents()
    assert cond()


def test_login_flow(app, monkeypatch):
    import footprog_desktop.viewmodels.session as s
    monkeypatch.setattr(s, "SupabaseSource", lambda auth: FakeSource())
    vm = SessionViewModel(FakeAuth())
    win = MainWindow(vm)
    win.show()
    vm.restore()
    wait(app, lambda: win.root.currentWidget() is win.login and win.login.send.isEnabled())
    win.login.email.setText("moi@test.fr")
    win.login.send.click()
    wait(app, lambda: win.login.steps.currentIndex() == 1)
    win.login.code.setText("000000")
    win.login.verify.click()
    wait(app, lambda: not win.login.err.isHidden())
    assert "expiré" in win.login.err.text()
    win.login.code.setText("123456")
    win.login.verify.click()
    wait(app, lambda: win.root.currentWidget() is win.app_page)
    assert win.account.text() == "moi@test.fr"
    assert win.overview_vm.recent_workouts()[0]["title"] == "Match"
    win.logout.click()
    wait(app, lambda: win.root.currentWidget() is win.login)


def test_backup_screenshot(app, tmp_path):
    backup = Path("/tmp/t/latest.json")
    if not backup.exists():
        pytest.skip("pas de sauvegarde réelle")
    vm = SessionViewModel(FakeAuth())
    win = MainWindow(vm)
    win.show()
    vm.open_backup(str(backup))
    wait(app, lambda: win.root.currentWidget() is win.app_page)
    app.processEvents()
    win.grab().save("/tmp/desktop_overview.png")
    assert win.account.text() == "Hors ligne (sauvegarde)"


def test_progress_screenshot(app):
    backup = Path("/tmp/t/latest.json")
    if not backup.exists():
        pytest.skip("pas de sauvegarde réelle")
    vm = SessionViewModel(FakeAuth())
    win = MainWindow(vm)
    win.resize(1200, 1500)
    win.show()
    vm.open_backup(str(backup))
    wait(app, lambda: win.root.currentWidget() is win.app_page)
    win.group.button(1).click()
    for i in range(4):  # chaque période se calcule sans erreur
        win.pages.currentWidget().period.button(i).click()
    win.pages.currentWidget().period.button(0).click()
    app.processEvents()
    win.grab().save("/tmp/desktop_progress.png")

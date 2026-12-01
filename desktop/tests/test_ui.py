"""Interface hors écran avec un faux service de compte (Supabase n'est pas joignable dans les tests)."""
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication, QLabel, QPushButton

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


class MemoryStore:
    """Base en mémoire qui sert à la fois de source de données et d'écrivain (remplace Supabase)."""

    def __init__(self):
        self.rows = {"programs": [], "program_sessions": []}

    def load(self):
        return Dataset.from_rows({k: [dict(r) for r in v] for k, v in self.rows.items()}, "compte test")

    def create_program(self, p):
        from footprog_desktop.services.writer import new_id
        pid = new_id()
        if p.active:
            for r in self.rows["programs"]:
                r["active"] = False
        self.rows["programs"].append({"id": pid, **p.fields()})
        for s in p.sessions:
            self.rows["program_sessions"].append({"id": new_id(), "program_id": pid, **s.row()})
        return pid

    def update_program(self, p):
        if p.active:
            for r in self.rows["programs"]:
                r["active"] = False
        r = next(r for r in self.rows["programs"] if r["id"] == p.id)
        r.update(p.fields())

    def delete_program(self, pid):
        self.rows["programs"] = [r for r in self.rows["programs"] if r["id"] != pid]
        self.rows["program_sessions"] = [r for r in self.rows["program_sessions"] if r["program_id"] != pid]

    def save_session(self, pid, s):
        from footprog_desktop.services.writer import new_id
        if s.id is None:
            self.rows["program_sessions"].append({"id": new_id(), "program_id": pid, **s.row()})
        else:
            next(r for r in self.rows["program_sessions"] if r["id"] == s.id).update(s.row())

    def delete_session(self, sid):
        self.rows["program_sessions"] = [r for r in self.rows["program_sessions"] if r["id"] != sid]


def test_program_generate_edit_delete(app, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    from footprog_desktop.views.program_dialogs import GenerateDialog, SessionDialog
    store = MemoryStore()
    vm = SessionViewModel(FakeAuth())
    vm.email = "moi@test.fr"
    vm.source = store
    vm.writer_factory = lambda: store
    win = MainWindow(vm)
    win.resize(1280, 1400)
    win.show()
    vm.reload()
    wait(app, lambda: win.root.currentWidget() is win.app_page)
    win.group.button(2).click()
    page = win.pages.currentWidget()
    assert page.empty.isVisible()

    # génération : on accepte le dialogue tel quel (lun/mer/ven libres, club mar/jeu, match dim)
    monkeypatch.setattr(GenerateDialog, "exec", lambda self: True)
    page.gen_btn.click()
    wait(app, lambda: len(win.program_vm.programs) == 1)
    p = win.program_vm.selected
    assert p.active and [s.day_of_week for s in p.sessions] == [0, 0, 2, 4, 4]  # compléments greffés lun/ven
    for _ in range(50):
        app.processEvents()
    assert page.grid_host.isVisible() and len(page.grid_host.findChildren(QPushButton)) == 7  # un « + » par jour
    assert p.collective_days == [1, 3] and p.match_day == 6  # calendrier du dialogue gardé
    tags = [w.text() for w in page.grid_host.findChildren(QLabel) if w.text().startswith("●")]
    assert sorted(tags) == ["● Club", "● Club", "● Match"]
    win.grab().save("/tmp/desktop_program.png")

    # édition d'une séance : durée 45 min
    s0 = p.sessions[0]

    def edit(self):
        self.duration.setValue(45)
        return True
    monkeypatch.setattr(SessionDialog, "exec", edit)
    page._edit_session(s0)
    wait(app, lambda: win.program_vm.selected.sessions[0].duration_min == 45)

    # suppression d'une séance
    monkeypatch.setattr(SessionDialog, "exec", lambda self: SessionDialog.REMOVE)
    page._edit_session(win.program_vm.selected.sessions[0])
    wait(app, lambda: len(win.program_vm.selected.sessions) == 4)

    # duplication (inactive), puis activation de la copie → l'original devient inactif
    page.dup_btn.click()
    wait(app, lambda: len(win.program_vm.programs) == 2)
    copy = next(x for x in win.program_vm.programs if x.name.endswith("(copie)"))
    assert not copy.active and len(copy.sessions) == 4
    win.program_vm.select(copy.id)
    page.active_btn.click()
    wait(app, lambda: win.program_vm.programs[0].id == copy.id and win.program_vm.programs[0].active)
    assert sum(x.active for x in win.program_vm.programs) == 1

    # suppression du programme
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    page.del_btn.click()
    wait(app, lambda: len(win.program_vm.programs) == 1)


def test_program_readonly_offline(app):
    backup = Path("/tmp/t/latest.json")
    if not backup.exists():
        pytest.skip("pas de sauvegarde réelle")
    vm = SessionViewModel(FakeAuth())
    win = MainWindow(vm)
    win.show()
    vm.open_backup(str(backup))
    wait(app, lambda: win.root.currentWidget() is win.app_page)
    win.group.button(2).click()
    page = win.pages.currentWidget()
    assert page.readonly.isVisible() and not page.gen_btn.isEnabled()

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
        self.rows = {"programs": [], "program_sessions": [], "goals": [], "goal_measurements": [], "workouts": [], "sleep_entries": [], "knowledge_reviews": [], "suggestions": []}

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

    def save_goal(self, g):
        from footprog_desktop.services.writer import new_id
        if g.id is None:
            self.rows["goals"].append({"id": new_id(), **g.fields()})
        else:
            next(r for r in self.rows["goals"] if r["id"] == g.id).update(g.fields())

    def set_goal_status(self, gid, status):
        next(r for r in self.rows["goals"] if r["id"] == gid)["status"] = status

    def delete_goal(self, gid):
        self.rows["goals"] = [r for r in self.rows["goals"] if r["id"] != gid]
        self.rows["goal_measurements"] = [r for r in self.rows["goal_measurements"] if r["goal_id"] != gid]

    def add_measurement(self, gid, m):
        from footprog_desktop.services.writer import new_id
        self.rows["goal_measurements"].append({"id": new_id(), "goal_id": gid, "date": m.date.isoformat(), "value": m.value, "note": m.note})

    def delete_measurement(self, mid):
        self.rows["goal_measurements"] = [r for r in self.rows["goal_measurements"] if r["id"] != mid]

    def insert_workouts(self, rows):
        from footprog_desktop.services.writer import new_id
        if any(r.get("external_id") and r["external_id"] in {w.get("external_id") for w in self.rows["workouts"]} for r in rows):
            raise RuntimeError("duplicate key value violates unique constraint")
        self.rows["workouts"] += [{"id": new_id(), **r} for r in rows]
        return len(rows)

    def save_review(self, rid, row):
        from footprog_desktop.services.writer import new_id
        if rid is None:
            rid = new_id()
            self.rows["knowledge_reviews"].append({"id": rid, **row})
        else:
            next(r for r in self.rows["knowledge_reviews"] if r["id"] == rid).update(row)
        return rid

    def apply_suggestions(self, ins, up, de):
        self.writes = getattr(self, "writes", 0) + 1
        self.rows["suggestions"] += [dict(r) for r in ins]
        for u in up:
            next(r for r in self.rows["suggestions"] if r["id"] == u["id"]).update(u)
        self.rows["suggestions"] = [r for r in self.rows["suggestions"] if r["id"] not in de]
        return len(ins) + len(up) + len(de)

    def delete_review(self, rid):
        self.rows["knowledge_reviews"] = [r for r in self.rows["knowledge_reviews"] if r["id"] != rid]

    def insert_sleep(self, rows):
        from footprog_desktop.services.writer import new_id
        self.rows["sleep_entries"] += [{"id": new_id(), **r} for r in rows]
        return len(rows)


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


def logged_in(app, store, size=(1280, 1300)):
    vm = SessionViewModel(FakeAuth())
    vm.email = "moi@test.fr"
    vm.source = store
    vm.writer_factory = lambda: store
    win = MainWindow(vm)
    win.resize(*size)
    win.show()
    vm.reload()
    wait(app, lambda: win.root.currentWidget() is win.app_page)
    return vm, win


def test_goals_create_measure_autodone(app, monkeypatch):
    from datetime import date as d
    from footprog_desktop.views.goal_dialogs import GoalDialog, MeasurementDialog
    store = MemoryStore()
    vm, win = logged_in(app, store)
    win.group.button(3).click()
    page = win.pages.currentWidget()

    def fill(self):  # modèle « Sprint 30 m (chrono) » + valeur de départ 4,8 s
        self.preset.setCurrentIndex(self.preset.findData("Sprint 30 m (chrono)"))
        self.has_base.setChecked(True)
        self.baseline.setValue(4.8)
        return True
    monkeypatch.setattr(GoalDialog, "exec", fill)
    page.new_btn.click()
    wait(app, lambda: len(win.goals_vm.all) == 1)
    g = win.goals_vm.all[0]
    assert (g.metric, g.direction, g.unit, g.baseline_value, g.period) == ("manual", "decrease", "s", 4.8, "total")

    def measure(v):
        def f(self):
            self.value.setValue(v)
            return True
        return f
    monkeypatch.setattr(MeasurementDialog, "exec", measure(4.55))
    page.add_measurement(win.goals_vm.all[0])
    wait(app, lambda: len(win.goals_vm.all[0].measurements) == 1)
    assert win.goals_vm.all[0].progress == 50.0 and win.goals_vm.all[0].status == "active"
    monkeypatch.setattr(MeasurementDialog, "exec", measure(4.3))
    page.add_measurement(win.goals_vm.all[0])
    wait(app, lambda: win.goals_vm.all and win.goals_vm.all[0].status == "done")  # atteint → clos tout seul
    win.goals_vm.set_filter(1)
    for _ in range(30):
        app.processEvents()
    win.grab().save("/tmp/desktop_goals.png")

    # objectif auto (séances/semaine) : unité imposée, catégorie gardée
    def fill2(self):
        self.title.setText("2 footings par semaine")
        self.metric.setCurrentIndex(self.metric.findData("sessions_count"))
        self.category.setCurrentIndex(self.category.findData("footing"))
        self.target.setValue(2)
        return True
    monkeypatch.setattr(GoalDialog, "exec", fill2)
    page.new_btn.click()
    wait(app, lambda: len(win.goals_vm.all) == 2)
    g2 = next(x for x in win.goals_vm.all if x.metric == "sessions_count")
    assert g2.unit == "séances" and g2.category == "footing" and g2.direction == "increase"

    from PySide6.QtWidgets import QMessageBox
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    page.delete(g2)
    wait(app, lambda: len(win.goals_vm.all) == 1)


def test_import_flow(app):
    ex = Path(__file__).resolve().parents[2] / "docs" / "exemples"
    store = MemoryStore()
    store.rows["workouts"].append({"id": 1, "date": "2026-11-22", "category": "footing", "title": "Footing dimanche",
                                   "duration_min": 40, "source": "manuel", "external_id": None})
    vm, win = logged_in(app, store, (1280, 1250))
    win.group.button(4).click()
    page = win.pages.currentWidget()
    win.import_vm.load_files([str(ex / f) for f in ("footing.gpx", "seance.tcx", "footing.fit", "sommeil.csv")] + [str(ex / "nope.gpx")])
    b = win.import_vm.batch
    assert len(b.activities) == 3 and len(b.errors) == 1
    assert [a.status for a in b.activities] == ["nouveau", "nouveau", "doublon ?"]  # FIT du 22/11 ≈ footing saisi
    assert b.activities[0].title == "Footing · montre 19:00" and b.activities[0].rpe == 4
    b.activities[1].rpe = 7
    for _ in range(30):
        app.processEvents()
    win.grab().save("/tmp/desktop_import.png")
    assert page.commit_btn.text().startswith("Importer 2 séances")
    page.commit_btn.click()
    wait(app, lambda: len(store.rows["workouts"]) == 3)
    assert {w["rpe"] for w in store.rows["workouts"][1:]} == {4, 7} and len(store.rows["sleep_entries"]) > 0
    wait(app, lambda: page.message.text().startswith("Importé"))
    # réimport des mêmes fichiers (après rechargement des données) : reconnu
    wait(app, lambda: len(win.import_vm.dataset["workouts"]) == 3)
    win.import_vm.load_files([str(ex / "footing.gpx")])
    assert win.import_vm.batch.activities[0].status == "déjà importé"


def test_coach_review_flow(app, tmp_path):
    import shutil
    from footprog_desktop.config import KNOWLEDGE_DIR
    kdir = tmp_path / "knowledge"
    shutil.copytree(KNOWLEDGE_DIR, kdir)
    store = MemoryStore()
    vm, win = logged_in(app, store, (1280, 900))
    win.coach_vm.dir = kdir
    vm.reload()
    wait(app, lambda: len(win.coach_vm.fiches) == 18)
    win.group.button(5).click()
    page = win.pages.currentWidget()
    first = win.coach_vm.selected
    assert first.theme == "prevention" and first.status == "a_valider" and page.right.isVisible()
    for _ in range(20):
        app.processEvents()
    win.grab().save("/tmp/desktop_coach.png")

    # valider avec un ajustement de dosage → passe à la fiche suivante
    page.edit_dose.setPlainText("1 série de 5, le mardi")
    page.note.setText("ok pour moi")
    page.ok.click()
    wait(app, lambda: win.coach_vm.progress[0] == 1)
    f = next(x for x in win.coach_vm.fiches if x.id == first.id)
    assert f.status == "validee" and f.effective("dosage") == "1 série de 5, le mardi" and f.review.note == "ok pour moi"
    assert win.coach_vm.selected_id != first.id and win.coach_vm.counts()[1] == 1

    # rejeter la suivante
    second = win.coach_vm.selected
    page.no.click()
    wait(app, lambda: win.coach_vm.progress[0] == 2)
    assert next(x for x in win.coach_vm.fiches if x.id == second.id).status == "rejetee"

    # fiche modifiée dans le dépôt → à revalider
    p = kdir / first.file
    p.write_text(p.read_text(encoding="utf-8").replace(first.titre, first.titre + " (v2)"), encoding="utf-8")
    vm.reload()
    wait(app, lambda: next(x for x in win.coach_vm.fiches if x.id == first.id).status == "a_revalider")

    # remettre à relire
    win.coach_vm.set_filter(2)
    win.coach_vm.select(second.id)
    page.reset_btn.click()
    wait(app, lambda: next(x for x in win.coach_vm.fiches if x.id == second.id).status == "a_valider")


def test_coach_readonly_when_table_missing(app):
    store = MemoryStore()
    real_load = store.load

    def load():
        ds = real_load()
        ds.missing_tables = ["knowledge_reviews"]
        return ds
    store.load = load
    vm, win = logged_in(app, store, (1280, 900))
    wait(app, lambda: len(win.coach_vm.fiches) == 18)
    win.group.button(5).click()
    page = win.pages.currentWidget()
    assert not page.ok.isEnabled() and "migration" in page.banner.text()


def test_coach_engine_sends_suggestions(app):
    from datetime import date
    store = MemoryStore()
    vm, win = logged_in(app, store, (1280, 900))
    win.coach_vm.today = date(2026, 12, 2)
    wait(app, lambda: len(win.coach_vm.fiches) == 18)
    assert store.rows["suggestions"] == [] and "Valide des fiches" in win.coach_vm.engine_status
    ante = next(f for f in win.coach_vm.fiches if f.id == "prev.antecedents")
    win.coach_vm.decide(ante, "validee")
    wait(app, lambda: len(store.rows["suggestions"]) == 1 and "à jour" in win.coach_vm.engine_status)
    s0 = store.rows["suggestions"][0]
    assert s0["source"] == "engine" and s0["status"] == "new" and s0["key"] == "engine.prev.antecedents:2026-12"
    writes = store.writes
    vm.reload()
    wait(app, lambda: "à jour" in win.coach_vm.engine_status)
    for _ in range(30):
        app.processEvents()
    assert store.writes == writes  # pas de réécriture quand rien ne change
    # « Ignorer » sur le téléphone : la suggestion reste ignorée, pas recréée
    s0["status"] = "dismissed"
    vm.reload()
    wait(app, lambda: "à jour" in win.coach_vm.engine_status)
    assert len(store.rows["suggestions"]) == 1 and store.rows["suggestions"][0]["status"] == "dismissed"
    # la condition disparaît (antécédent saisi) : rien à supprimer car ignorée ; une suggestion ouverte, elle, serait retirée
    win.group.button(5).click()
    page = win.pages.currentWidget()
    assert page.engine_btn.isEnabled()

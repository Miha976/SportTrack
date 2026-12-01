from __future__ import annotations

from dataclasses import replace
from datetime import date, timedelta

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QDateEdit, QDoubleSpinBox, QFormLayout, QFrame, QGridLayout, QHBoxLayout,
                               QHeaderView, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPushButton,
                               QScrollArea, QSizePolicy, QSpinBox, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from ..models.program import DAYS, DAYS_SHORT, INTENSITIES, Program, ProgramSession
from ..viewmodels.program import ProgramViewModel
from . import theme
from .program_dialogs import GenerateDialog, SessionDialog, day_checks, from_qdate, to_qdate


def _clear(layout):
    while layout.count():
        it = layout.takeAt(0)
        if it.widget():
            it.widget().hide()
            it.widget().deleteLater()
        elif it.layout():
            _clear(it.layout())


class Card(QFrame):
    def __init__(self, title: str = ""):
        super().__init__(objectName="card")
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(16, 14, 16, 14)
        self.lay.setSpacing(10)
        if title:
            self.lay.addWidget(QLabel(title, objectName="h2"))


class SessionButton(QFrame):
    """Carte cliquable d'une séance type : texte sur plusieurs lignes, s'adapte à la largeur de la colonne."""
    clicked = Signal()

    def __init__(self, s: ProgramSession):
        super().__init__()
        label, color = theme.CATEGORIES.get(s.category, (s.category, theme.TEXT2))
        self.setObjectName("sess")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(f"{label}\n{s.content}" if s.content else label)
        self.setStyleSheet(f"#sess {{ border:1px solid {theme.BORDER}; border-left:4px solid {color}; border-radius:8px; "
                           f"background:{theme.SURFACE2}; }} #sess:hover {{ background:{theme.SURFACE3}; }}")
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Minimum)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 8, 8, 8)
        lay.setSpacing(2)
        t = QLabel(s.title)
        t.setWordWrap(True)
        lay.addWidget(t)
        lay.addWidget(QLabel(f"{s.duration_min} min · {INTENSITIES.get(s.intensity, s.intensity).lower()}", objectName="faint"))

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mouseReleaseEvent(e)


class ProgramPage(QScrollArea):
    def __init__(self, vm: ProgramViewModel):
        super().__init__()
        self.vm = vm
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        body = QWidget(objectName="page")
        self.setWidget(body)
        lay = QVBoxLayout(body)
        lay.setContentsMargins(28, 24, 28, 24)
        lay.setSpacing(16)

        head = QHBoxLayout()
        head.addWidget(QLabel("Programme", objectName="h1"), 1)
        self.gen_btn = QPushButton("Générer un programme…", objectName="primary")
        self.new_btn = QPushButton("Programme vide")
        head.addWidget(self.new_btn)
        head.addWidget(self.gen_btn)
        lay.addLayout(head)
        self.readonly = QLabel("Hors ligne : lecture seule. Connecte-toi à ton compte pour modifier les programmes.", objectName="muted")
        lay.addWidget(self.readonly)

        row = QHBoxLayout()
        row.setSpacing(16)
        self.list = QListWidget()
        self.list.setFixedWidth(240)
        self.list.setStyleSheet(f"QListWidget {{ background:{theme.SURFACE}; border:1px solid {theme.BORDER}; border-radius:16px; padding:6px; }}"
                                f"QListWidget::item {{ padding:10px; border-radius:8px; }}"
                                f"QListWidget::item:selected {{ background:{theme.SURFACE3}; color:{theme.TEXT}; }}")
        row.addWidget(self.list, 0, Qt.AlignmentFlag.AlignTop)

        # en-tête du programme (à droite de la liste), puis grille et tableau sur toute la largeur
        self.info = Card()
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        self.f_name = QLineEdit()
        self.f_desc = QLineEdit()
        self.f_desc.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.f_start = QDateEdit(calendarPopup=True)
        self.f_start.setDisplayFormat("dd/MM/yyyy")
        self.f_weeks = QSpinBox(minimum=1, maximum=52, suffix=" semaines")
        self.f_prog = QDoubleSpinBox(minimum=0, maximum=20, singleStep=1, decimals=1, suffix=" % / semaine")
        self.f_deload = QSpinBox(minimum=0, maximum=12, specialValueText="jamais", prefix="toutes les ", suffix=" semaines")
        coll_w, self.f_coll = day_checks([])
        self.f_match = QComboBox()
        self.f_match.addItem("Pas de match", None)
        for i, d in enumerate(DAYS):
            self.f_match.addItem(d.capitalize(), i)
        for label, w in [("Nom", self.f_name), ("Description", self.f_desc), ("Début", self.f_start), ("Durée", self.f_weeks),
                         ("Progression", self.f_prog), ("Décharge", self.f_deload), ("Entraînements club", coll_w),
                         ("Jour de match", self.f_match)]:
            form.addRow(label, w)
        self.info.lay.addLayout(form)
        self.status = QLabel(objectName="muted")
        self.info.lay.addWidget(self.status)
        actions = QHBoxLayout()
        self.save_btn = QPushButton("Enregistrer", objectName="primary")
        self.active_btn = QPushButton()
        self.dup_btn = QPushButton("Dupliquer")
        self.del_btn = QPushButton("Supprimer")
        self.active_btn.setMinimumWidth(110)
        for b in (self.save_btn, self.active_btn, self.dup_btn):
            actions.addWidget(b)
        actions.addStretch(1)
        actions.addWidget(self.del_btn)
        self.info.lay.addLayout(actions)
        row.addWidget(self.info, 1)
        self.empty = QLabel("Aucun programme. Génère-en un à partir de tes disponibilités, ou pars d'un programme vide.", objectName="muted")
        row.addWidget(self.empty, 1, Qt.AlignmentFlag.AlignTop)
        lay.addLayout(row)

        # semaine type
        self.week = Card("Semaine type")
        self.week.lay.addWidget(QLabel("Durées de base (semaine 1). Clique une séance pour la modifier.", objectName="faint"))
        self.grid_host: QWidget | None = None
        lay.addWidget(self.week)

        # progression semaine par semaine
        self.plan = Card("Semaine par semaine")
        self.plan.lay.addWidget(QLabel("Durées appliquées par le téléphone : +progression chaque semaine, décharge à 60 %.", objectName="faint"))
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Semaine", "Du", "Charge", "Minutes prévues"])
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.plan.lay.addWidget(self.table)
        lay.addWidget(self.plan)
        lay.addStretch(1)

        self.list.currentItemChanged.connect(self._on_pick)
        self.gen_btn.clicked.connect(self._generate)
        self.new_btn.clicked.connect(self._new_empty)
        self.save_btn.clicked.connect(self._save)
        self.active_btn.clicked.connect(self._toggle_active)
        self.dup_btn.clicked.connect(lambda: self.vm.duplicate(self.vm.selected))
        self.del_btn.clicked.connect(self._delete)
        vm.changed.connect(self.render)
        vm.selection_changed.connect(self.render_selected)

    # ----- rendu
    def render(self):
        self.readonly.setVisible(not self.vm.can_write)
        for w in (self.gen_btn, self.new_btn):
            w.setEnabled(self.vm.can_write)
        self.list.blockSignals(True)
        self.list.clear()
        for p in self.vm.programs:
            it = QListWidgetItem(f"{p.name}{'  · actif' if p.active else ''}\n"
                                 f"{p.start_date.strftime('%d/%m/%y')} → {p.end_date.strftime('%d/%m/%y')}")
            it.setData(Qt.ItemDataRole.UserRole, p.id)
            if not p.active:
                it.setForeground(Qt.GlobalColor.gray)
            self.list.addItem(it)
            if p.id == self.vm.selected_id:
                self.list.setCurrentItem(it)
        self.list.blockSignals(False)
        self.list.setVisible(bool(self.vm.programs))
        self.render_selected()

    def render_selected(self):
        p = self.vm.selected
        for w in (self.info, self.week, self.plan):
            w.setVisible(p is not None)
        self.empty.setVisible(p is None)
        if p is None:
            return
        edit = self.vm.can_write
        self.f_name.setText(p.name)
        self.f_desc.setText(p.description)
        self.f_desc.setCursorPosition(0)
        self.f_start.setDate(to_qdate(p.start_date))
        self.f_weeks.setValue(p.weeks)
        self.f_prog.setValue(p.progression_pct)
        self.f_deload.setValue(p.deload_every)
        for i, b in enumerate(self.f_coll):
            b.setChecked(i in p.collective_days)
        self.f_match.setCurrentIndex(0 if p.match_day is None else p.match_day + 1)
        for w in (self.f_name, self.f_desc, self.f_start, self.f_weeks, self.f_prog, self.f_deload, self.f_match, *self.f_coll):
            w.setEnabled(edit)
        today = date.today()
        state = ("en cours" if p.start_date <= today <= p.end_date else "à venir" if today < p.start_date else "terminé")
        self.status.setText(f"{'Actif' if p.active else 'Inactif'} · {state} · {len(p.sessions)} séances par semaine"
                            + ("" if p.active else " · seul le programme actif apparaît sur le téléphone"))
        self.active_btn.setText("Désactiver" if p.active else "Activer")
        for b in (self.save_btn, self.active_btn, self.dup_btn, self.del_btn):
            b.setEnabled(edit)

        # grille reconstruite dans un nouveau conteneur (les widgets ajoutés à un parent visible s'affichent)
        if self.grid_host is not None:
            self.grid_host.hide()
            self.grid_host.deleteLater()
        self.grid_host = QWidget()
        self.grid = QGridLayout(self.grid_host)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(8)
        for d, name in enumerate(DAYS_SHORT):
            self.grid.addWidget(QLabel(name, objectName="muted"), 0, d, Qt.AlignmentFlag.AlignHCenter)
            col = QVBoxLayout()
            col.setSpacing(6)
            fixed = (["match"] if d == p.match_day else []) + (["collectif"] if d in p.collective_days else [])
            for cat in fixed:
                label, color = theme.CATEGORIES[cat]
                tag = QLabel(f"● {'Match' if cat == 'match' else 'Club'}")
                tag.setToolTip(f"{label} (calendrier fixe, hors programme)")
                tag.setAlignment(Qt.AlignmentFlag.AlignCenter)
                tag.setStyleSheet(f"color:{theme.TEXT}; background:{theme.BG2}; border:1px solid {color}; border-radius:8px; padding:6px;")
                tag.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
                col.addWidget(tag)
            for s in [s for s in p.sessions if s.day_of_week == d]:
                b = SessionButton(s)
                b.clicked.connect(lambda s=s: self._edit_session(s))
                col.addWidget(b)
            if edit:
                add = QPushButton("+")
                add.setToolTip("Ajouter une séance ce jour")
                add.setStyleSheet(f"QPushButton {{ color:{theme.TEXT3}; border:1px dashed {theme.BORDER_STRONG}; background:transparent; }}")
                add.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
                add.clicked.connect(lambda _=False, d=d: self._edit_session(ProgramSession(d, "technique_mur", "", 30)))
                col.addWidget(add)
            col.addStretch(1)
            self.grid.addLayout(col, 1, d)
        for d in range(7):
            self.grid.setColumnStretch(d, 1)
        warn = p.warnings()
        if warn:
            box = QLabel("<br>".join(f"⚠ {w}" for w in warn))
            box.setWordWrap(True)
            box.setStyleSheet(f"color:{theme.WARN}; padding-top:6px;")
            self.grid.addWidget(box, 2, 0, 1, 7)
        self.week.lay.addWidget(self.grid_host)

        plan = p.week_plan()
        self.table.setRowCount(len(plan))
        for r, w in enumerate(plan):
            vals = [f"S{w['week']}", w["start"].strftime("%d/%m/%Y"),
                    "Décharge (60 %)" if w["deload"] else f"{round(w['factor'] * 100)} %", f"{w['minutes']} min"]
            for c, v in enumerate(vals):
                it = QTableWidgetItem(v)
                if w["start"] <= today < w["start"].fromordinal(w["start"].toordinal() + 7):
                    f = it.font()
                    f.setBold(True)
                    it.setFont(f)
                self.table.setItem(r, c, it)
        self.table.resizeRowsToContents()
        self.table.setFixedHeight(self.table.horizontalHeader().height() + self.table.verticalHeader().length() + 4)

    # ----- actions
    def _on_pick(self, cur, _prev):
        if cur is not None:
            self.vm.select(cur.data(Qt.ItemDataRole.UserRole))

    def _form_program(self) -> Program:
        p = self.vm.selected
        return replace(p, name=self.f_name.text().strip() or p.name, description=self.f_desc.text().strip(),
                       start_date=from_qdate(self.f_start.date()), weeks=self.f_weeks.value(),
                       progression_pct=self.f_prog.value(), deload_every=self.f_deload.value(),
                       collective_days=[i for i, b in enumerate(self.f_coll) if b.isChecked()], match_day=self.f_match.currentData())

    def _save(self):
        self.vm.save_program(self._form_program())

    def _toggle_active(self):
        p = self._form_program()
        self.vm.set_active(p, not p.active)

    def _generate(self):
        dlg = GenerateDialog(self)
        if dlg.exec():
            self.vm.create(dlg.result_program())

    def _new_empty(self):
        today = date.today()
        self.vm.create(Program("Nouveau programme", today + timedelta(days=(7 - today.weekday()) % 7 or 7), active=False))

    def _edit_session(self, s: ProgramSession):
        if not self.vm.can_write:
            return
        dlg = SessionDialog(s, self)
        res = dlg.exec()
        if res == SessionDialog.REMOVE:
            self.vm.delete_session(s)
        elif res:
            self.vm.save_session(self.vm.selected, dlg.result_session())

    def _delete(self):
        p = self.vm.selected
        r = QMessageBox.question(self, "Supprimer le programme",
                                 f"Supprimer « {p.name} » et ses {len(p.sessions)} séances types ?\n"
                                 "Les séances déjà réalisées restent dans ton historique.")
        if r == QMessageBox.StandardButton.Yes:
            self.vm.delete(p)

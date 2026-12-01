from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QFileDialog, QFrame, QHBoxLayout, QHeaderView, QLabel,
                               QLineEdit, QPushButton, QScrollArea, QSpinBox, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from ..models.imports import IMPORTED, MAYBE_DUP, NEW, NIGHT_EXISTS
from ..services.analytics import fmt_minutes
from ..viewmodels.imports import ImportViewModel
from . import theme

STATUS_COLOR = {NEW: theme.GOOD, IMPORTED: theme.TEXT3, MAYBE_DUP: theme.WARN, NIGHT_EXISTS: theme.TEXT3}
EXTS = (".gpx", ".tcx", ".fit", ".csv")


class Card(QFrame):
    def __init__(self, title: str, sub: str = ""):
        super().__init__(objectName="card")
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(16, 14, 16, 14)
        self.lay.setSpacing(8)
        self.lay.addWidget(QLabel(title, objectName="h2"))
        if sub:
            s = QLabel(sub, objectName="faint")
            s.setWordWrap(True)
            self.lay.addWidget(s)


def _table(headers: list[str]) -> QTableWidget:
    t = QTableWidget(0, len(headers))
    t.setHorizontalHeaderLabels(headers)
    t.verticalHeader().hide()
    t.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
    t.setShowGrid(False)
    t.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    t.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    t.verticalHeader().setDefaultSectionSize(44)
    t.setStyleSheet("QLineEdit, QComboBox, QSpinBox { padding: 3px 8px; }")
    return t


def _fit_height(t: QTableWidget) -> None:
    t.setFixedHeight(t.horizontalHeader().height() + t.verticalHeader().length() + 4)


def _item(text: str, color: str | None = None, align_right: bool = False) -> QTableWidgetItem:
    it = QTableWidgetItem(text)
    it.setFlags(it.flags() & ~Qt.ItemFlag.ItemIsEditable)
    if color:
        it.setForeground(Qt.GlobalColor.white)
        from PySide6.QtGui import QColor
        it.setForeground(QColor(color))
    if align_right:
        it.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
    return it


class ImportPage(QScrollArea):
    def __init__(self, vm: ImportViewModel):
        super().__init__()
        self.vm = vm
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setAcceptDrops(True)
        body = QWidget(objectName="page")
        self.setWidget(body)
        lay = QVBoxLayout(body)
        lay.setContentsMargins(28, 24, 28, 24)
        lay.setSpacing(16)

        head = QHBoxLayout()
        head.addWidget(QLabel("Montre & import", objectName="h1"), 1)
        self.pick = QPushButton("Choisir des fichiers…", objectName="primary")
        head.addWidget(self.pick)
        lay.addLayout(head)
        intro = QLabel("Activités : GPX, TCX ou FIT, exportés depuis Garmin Connect, Polar Flow, Coros, Suunto, Strava…  "
                       "Sommeil : CSV avec au moins les colonnes date et duration_min. Tu peux aussi glisser les fichiers ici. "
                       "Rien n'est enregistré avant « Importer » : vérifie le type de séance et l'effort ressenti (RPE).", objectName="muted")
        intro.setWordWrap(True)
        lay.addWidget(intro)
        self.readonly = QLabel("Hors ligne : connecte-toi pour importer.", objectName="muted")
        lay.addWidget(self.readonly)
        self.errors = QLabel(objectName="error")
        self.errors.setWordWrap(True)
        lay.addWidget(self.errors)
        self.message = QLabel()
        self.message.setStyleSheet(f"color:{theme.GOOD};")
        lay.addWidget(self.message)

        self.acts_card = Card("Activités", "Le RPE est prérempli selon le type de séance : ajuste-le à ton ressenti, il sert au calcul de la charge.")
        self.acts = _table(["", "Date", "Fichier", "Titre", "Type", "Durée", "Distance", "FC moy.", "RPE", "Statut"])
        self.acts.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.acts_card.lay.addWidget(self.acts)
        self.acts_notes = QLabel(objectName="muted")
        self.acts_notes.setWordWrap(True)
        self.acts_card.lay.addWidget(self.acts_notes)
        lay.addWidget(self.acts_card)

        self.sleep_card = Card("Sommeil", "Une seule nuit par date : les nuits déjà saisies sont ignorées (modifie-les sur le téléphone).")
        self.sleep = _table(["", "Date", "Type", "Horaires", "Durée", "Qualité", "Réveils", "Statut"])
        self.sleep.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.sleep_card.lay.addWidget(self.sleep)
        lay.addWidget(self.sleep_card)

        foot = QHBoxLayout()
        self.clear_btn = QPushButton("Vider")
        self.commit_btn = QPushButton(objectName="primary")
        foot.addStretch(1)
        foot.addWidget(self.clear_btn)
        foot.addWidget(self.commit_btn)
        self.foot = QWidget()
        self.foot.setLayout(foot)
        lay.addWidget(self.foot)

        self.recent_card = Card("Derniers imports")
        self.recent = _table(["Date", "Titre", "Type", "Durée", "Source"])
        self.recent.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.recent_card.lay.addWidget(self.recent)
        lay.addWidget(self.recent_card)
        lay.addStretch(1)

        self.pick.clicked.connect(self._pick)
        self.clear_btn.clicked.connect(vm.clear)
        self.commit_btn.clicked.connect(self._commit)
        vm.changed.connect(self.render)
        vm.done.connect(self._done)

    # ----- glisser-déposer
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        paths = [u.toLocalFile() for u in e.mimeData().urls() if u.toLocalFile().lower().endswith(EXTS)]
        if paths and self.vm.can_write:
            self.message.clear()
            self.vm.load_files(paths)

    def _pick(self):
        paths, _ = QFileDialog.getOpenFileNames(self, "Fichiers à importer", "", "Activités et sommeil (*.gpx *.tcx *.fit *.csv)")
        if paths:
            self.message.clear()
            self.vm.load_files(paths)

    def _commit(self):
        self.message.clear()
        self.vm.commit()

    def _done(self, msg: str):
        self.message.setText(msg)

    # ----- rendu
    def render(self):
        edit = self.vm.can_write
        self.readonly.setVisible(not edit)
        self.pick.setEnabled(edit)
        b = self.vm.batch
        self.errors.setText("<br>".join(b.errors))
        self.errors.setVisible(bool(b.errors))
        self._render_acts(b.activities)
        self._render_sleep(b.sleep)
        self.foot.setVisible(bool(b.activities or b.sleep))
        self._update_commit()
        self._render_recent()

    def _check(self, item, table, row):
        box = QCheckBox()
        box.setChecked(item.selected)
        box.setEnabled(item.status not in (IMPORTED, NIGHT_EXISTS))

        def toggled(v):
            item.selected = v
            self._update_commit()
        box.toggled.connect(toggled)
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(8, 0, 0, 0)
        h.addWidget(box)
        table.setCellWidget(row, 0, w)

    def _render_acts(self, items):
        self.acts_card.setVisible(bool(items))
        t = self.acts
        t.setRowCount(len(items))
        for r, a in enumerate(items):
            d = a.data
            self._check(a, t, r)
            t.setItem(r, 1, _item(d["date"].strftime("%d/%m/%Y")))
            t.setItem(r, 2, _item(a.file))
            title = QLineEdit(a.title)
            title.textChanged.connect(lambda v, a=a: setattr(a, "title", v))
            t.setCellWidget(r, 3, title)
            cat = QComboBox()
            for k, (label, _c) in theme.CATEGORIES.items():
                cat.addItem(label, k)
            cat.setCurrentIndex(cat.findData(a.category))
            cat.currentIndexChanged.connect(lambda _i, a=a, c=cat: setattr(a, "category", c.currentData()))
            t.setCellWidget(r, 4, cat)
            t.setItem(r, 5, _item(f"{round(d['duration_min'])} min", align_right=True))
            t.setItem(r, 6, _item(f"{d['distance_km']:.2f} km".replace(".", ",") if d.get("distance_km") else "—", align_right=True))
            t.setItem(r, 7, _item(str(d["avg_hr"]) if d.get("avg_hr") else "—", align_right=True))
            rpe = QSpinBox(minimum=1, maximum=10, value=a.rpe or 5)
            rpe.valueChanged.connect(lambda v, a=a: setattr(a, "rpe", v))
            t.setCellWidget(r, 8, rpe)
            st = _item(a.status, STATUS_COLOR[a.status])
            st.setToolTip(a.hint or a.status)
            t.setItem(r, 9, st)
        t.resizeColumnsToContents()
        hh = t.horizontalHeader()
        hh.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        t.setColumnWidth(3, 210)
        t.setColumnWidth(4, 170)
        t.setColumnWidth(8, 64)
        hh.setSectionResizeMode(9, QHeaderView.ResizeMode.Stretch)
        _fit_height(t)
        notes = [f"{a.data['date'].strftime('%d/%m')} · {a.file} : {a.hint}"
                 + (" — coche la ligne pour l'importer quand même." if a.status == MAYBE_DUP else ".")
                 for a in items if a.hint]
        self.acts_notes.setText("<br>".join(notes))
        self.acts_notes.setVisible(bool(notes))

    def _render_sleep(self, items):
        self.sleep_card.setVisible(bool(items))
        t = self.sleep
        t.setRowCount(len(items))
        for r, s in enumerate(items):
            d = s.data
            self._check(s, t, r)
            vals = [d["date"].strftime("%d/%m/%Y"), "Sieste" if d["kind"] == "nap" else "Nuit",
                    f"{d['bedtime']} → {d['wake_time']}" if d.get("bedtime") and d.get("wake_time") else "—",
                    fmt_minutes(d["duration_min"]), f"{d['quality']}/5" if d.get("quality") else "—",
                    str(d["awakenings"]) if d.get("awakenings") is not None else "—"]
            for c, v in enumerate(vals, start=1):
                t.setItem(r, c, _item(v, align_right=c in (4, 5, 6)))
            t.setItem(r, 7, _item(s.status, STATUS_COLOR[s.status]))
        t.resizeColumnsToContents()
        t.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        _fit_height(t)

    def _update_commit(self):
        a, s = self.vm.selected_counts
        parts = ([f"{a} séance{'s' if a > 1 else ''}"] if a else []) + ([f"{s} entrée{'s' if s > 1 else ''} de sommeil"] if s else [])
        self.commit_btn.setText("Importer " + " et ".join(parts) if parts else "Rien à importer")
        self.commit_btn.setEnabled(bool(parts) and self.vm.can_write)

    def _render_recent(self):
        ds = self.vm.dataset
        w = ds["workouts"] if ds is not None else None
        rows = []
        if w is not None and len(w):
            rows = w[w["source"].isin(["gpx", "tcx", "fit"])].sort_values(["date", "id"], ascending=False).head(8).to_dict("records")
        self.recent_card.setVisible(bool(rows))
        self.recent.setRowCount(len(rows))
        for r, x in enumerate(rows):
            vals = [x["date"].strftime("%d/%m/%Y"), x["title"] or "", theme.CATEGORIES.get(x["category"], (x["category"],))[0],
                    f"{round(x['duration_min'] or 0)} min", x["source"].upper()]
            for c, v in enumerate(vals):
                self.recent.setItem(r, c, _item(v, align_right=c == 3))
        self.recent.resizeColumnsToContents()
        self.recent.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        _fit_height(self.recent)

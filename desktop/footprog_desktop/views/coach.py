"""Écran « Coach · fiches » : relire chaque fiche de la base de connaissances avant que le moteur l'utilise."""
from __future__ import annotations

from html import escape

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QAbstractItemView, QListView, QButtonGroup, QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QPlainTextEdit,
                               QProgressBar, QPushButton, QScrollArea, QSizePolicy, QVBoxLayout, QWidget)

from ..models.knowledge import ACTION_LABEL, EDITABLE, LEVEL_LABEL, MISSING_FACTS, STATUS_LABEL, THEME_LABEL, Fiche
from ..viewmodels.coach import FILTERS, CoachViewModel
from . import theme

ACCENT = "#34d399"
STATUS_COLOR = {"a_valider": theme.TEXT3, "a_revalider": theme.WARN, "validee": theme.GOOD, "rejetee": theme.CRITICAL}
STATUS_ICON = {"a_valider": "○", "a_revalider": "↻", "validee": "✓", "rejetee": "✕"}
LEVEL_COLOR = {"A": theme.GOOD, "B": "#60a5fa", "C": theme.WARN}


def _chip(text: str, color: str) -> str:
    return (f"<span style='color:{theme.TEXT}; background:{theme.BG2}; border:1px solid {color};"
            f" border-radius:6px; padding:1px 6px'>&nbsp;{escape(text)}&nbsp;</span>")


def _section(title: str, body: str) -> str:
    return f"<p style='margin:14px 0 4px 0; color:{theme.TEXT3}; font-weight:600'>{escape(title).upper()}</p>{body}"


def _text(v) -> str:
    if v is None or v == "":
        return f"<span style='color:{theme.TEXT3}'>—</span>"
    if isinstance(v, list):
        return "<ul style='margin:0 0 0 -20px'>" + "".join(f"<li>{escape(str(x))}</li>" for x in v) + "</ul>"
    return escape(str(v)).replace("\n", "<br>")


def fiche_html(f: Fiche) -> str:
    level = f.niveau_preuve
    head = (f"<p style='margin:0 0 8px 0'>{_chip(THEME_LABEL.get(f.theme, f.theme), ACCENT)} "
            f"{_chip(f'{level} · {LEVEL_LABEL[level]}', LEVEL_COLOR[level])} "
            f"{_chip(STATUS_ICON[f.status] + ' ' + STATUS_LABEL[f.status], STATUS_COLOR[f.status])}</p>")
    facts = " ".join(_chip(x, theme.BORDER_STRONG if x not in MISSING_FACTS else theme.CRITICAL) for x in f.faits_requis)
    sources = "".join(f"<li><a style='color:#60a5fa' href='{escape(s['url'])}'>{escape(s['ref'])}</a></li>" for s in f.sources)
    act = f.action
    over = f.review.overrides if f.review else {}
    cond = _text(f.conditions) + (f"<p style='color:{ACCENT}'>Ton ajustement : {_text(over['conditions'])}</p>" if "conditions" in over else "")
    dose = _text(f.dosage) + (f"<p style='color:{ACCENT}'>Ton ajustement : {_text(over['dosage'])}</p>" if "dosage" in over else "")
    return (head + f"<p style='margin:0'>{_text(f.principe)}</p>"
            + _section("Chiffres clés", _text(f.chiffres))
            + _section("Quand", _text(f.applicable_si))
            + _section("Déclencheurs", cond)
            + _section("Action proposée", f"<b>{escape(ACTION_LABEL.get(act['type'], act['type']))}</b> — {_text(act['detail'])}")
            + _section("Dosage", dose)
            + _section("Contre-indications", _text(f.contre_indications))
            + _section("Limites", _text(f.limites))
            + _section("Données utilisées", facts)
            + _section("Sources", f"<ul style='margin:0 0 0 -20px'>{sources}</ul>"))


class CoachPage(QWidget):
    def __init__(self, vm: CoachViewModel):
        super().__init__(objectName="page")
        self.vm = vm
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 24, 28, 16)
        lay.setSpacing(12)

        head = QHBoxLayout()
        title = QVBoxLayout()
        title.addWidget(QLabel("Coach · fiches", objectName="h1"))
        sub = QLabel("Relis chaque fiche : seules les fiches validées seront appliquées à tes données par le moteur.", objectName="muted")
        sub.setWordWrap(True)
        title.addWidget(sub)
        head.addLayout(title, 1)
        self.filters = QButtonGroup(self)
        for i, (label, _k) in enumerate(FILTERS):
            b = QPushButton(label, objectName="seg")
            b.setCheckable(True)
            self.filters.addButton(b, i)
            head.addWidget(b, 0, Qt.AlignmentFlag.AlignBottom)
        self.filters.idClicked.connect(vm.set_filter)
        lay.addLayout(head)

        prow = QHBoxLayout()
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(6)
        self.bar.setStyleSheet(f"QProgressBar{{background:{theme.SURFACE3};border:none;border-radius:3px;}}"
                               f"QProgressBar::chunk{{background:{ACCENT};border-radius:3px;}}")
        self.bar_label = QLabel(objectName="faint")
        prow.addWidget(self.bar, 1)
        prow.addWidget(self.bar_label)
        lay.addLayout(prow)
        erow = QHBoxLayout()
        self.engine_label = QLabel(objectName="muted")
        self.engine_btn = QPushButton("Voir les suggestions du jour")
        self.engine_btn.clicked.connect(self._show_candidates)
        erow.addWidget(self.engine_label, 1)
        erow.addWidget(self.engine_btn)
        lay.addLayout(erow)
        self.banner = QLabel(objectName="muted")
        self.banner.setWordWrap(True)
        lay.addWidget(self.banner)

        body = QHBoxLayout()
        body.setSpacing(16)
        self.list = QListWidget()
        self.list.setFixedWidth(330)
        self.list.setWordWrap(True)
        self.list.setTextElideMode(Qt.TextElideMode.ElideNone)
        self.list.setResizeMode(QListView.ResizeMode.Adjust)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.list.setStyleSheet(f"QListWidget {{ background:{theme.SURFACE}; border:1px solid {theme.BORDER}; border-radius:16px; padding:6px; }}"
                                f"QListWidget::item {{ padding:9px 8px; border-radius:8px; }}"
                                f"QListWidget::item:selected {{ background:{theme.SURFACE3}; color:{theme.TEXT}; }}")
        body.addWidget(self.list)

        right = QFrame(objectName="card")
        rl = QVBoxLayout(right)
        rl.setContentsMargins(18, 16, 18, 16)
        rl.setSpacing(10)
        self.title = QLabel(objectName="h2")
        self.title.setWordWrap(True)
        self.title.setStyleSheet("font-size:18px;")
        rl.addWidget(self.title)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.detail = QLabel()
        self.detail.setWordWrap(True)
        self.detail.setTextFormat(Qt.TextFormat.RichText)
        self.detail.setOpenExternalLinks(True)
        self.detail.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.detail.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.detail.setStyleSheet(f"color:{theme.TEXT2}; font-size:13.5px;")
        scroll.setStyleSheet("QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; }")
        holder = QWidget()
        holder.setObjectName("holder")
        hl = QVBoxLayout(holder)
        hl.setContentsMargins(0, 0, 8, 0)
        hl.addWidget(self.detail)
        hl.addStretch(1)
        scroll.setWidget(holder)
        rl.addWidget(scroll, 1)

        # Décision
        self.adjust = QWidget()
        al = QVBoxLayout(self.adjust)
        al.setContentsMargins(0, 0, 0, 0)
        al.setSpacing(6)
        al.addWidget(QLabel("Ajuster pour toi (facultatif) — le moteur utilisera ta version", objectName="faint"))
        self.edit_cond = QPlainTextEdit(placeholderText="Déclencheurs à ta façon, ex. « monotonie > 2,2 »…")
        self.edit_dose = QPlainTextEdit(placeholderText="Dosage à ta façon, ex. « Nordic : 2 × 4 le mardi »…")
        for e in (self.edit_cond, self.edit_dose):
            e.setFixedHeight(54)
            al.addWidget(e)
        self.note = QLineEdit(placeholderText="Note (pourquoi tu valides ou rejettes)")
        al.addWidget(self.note)
        rl.addWidget(self.adjust)
        actions = QHBoxLayout()
        self.ok = QPushButton("✓ Valider", objectName="primary")
        self.ok.setStyleSheet(f"QPushButton#primary {{ background:{ACCENT}; }}")
        self.no = QPushButton("✕ Rejeter")
        self.reset_btn = QPushButton("Remettre à relire")
        actions.addWidget(self.ok)
        actions.addWidget(self.no)
        actions.addStretch(1)
        actions.addWidget(self.reset_btn)
        rl.addLayout(actions)
        body.addWidget(right, 1)
        self.right = right
        lay.addLayout(body, 1)
        self.empty = QLabel(objectName="muted")
        lay.addWidget(self.empty)

        self.list.currentItemChanged.connect(lambda cur, _p: cur and vm.select(cur.data(Qt.ItemDataRole.UserRole)))
        self.ok.clicked.connect(lambda: self._decide("validee"))
        self.no.clicked.connect(lambda: self._decide("rejetee"))
        self.reset_btn.clicked.connect(lambda: vm.selected and vm.reset(vm.selected))
        vm.changed.connect(self.render)
        vm.engine_changed.connect(self.render_engine)
        vm.selection_changed.connect(self.render_selected)

    def render_engine(self):
        self.engine_label.setText(f"🤖 {self.vm.engine_status}" if self.vm.engine_status else "")
        self.engine_btn.setEnabled(bool(self.vm.candidates))

    def _show_candidates(self):
        from PySide6.QtWidgets import QDialog, QDialogButtonBox
        dlg = QDialog(self)
        dlg.setWindowTitle("Le coach aujourd'hui")
        dlg.setMinimumWidth(620)
        lay = QVBoxLayout(dlg)
        colors = {"high": theme.CRITICAL, "normal": theme.WARN, "low": theme.GOOD}
        labels = {"high": "Priorité", "normal": "Conseil", "low": "Info"}
        html = []
        for c in self.vm.candidates:
            acts = "".join(f"<li>{escape(a)}</li>" for a in c.actions)
            html.append(f"<p style='margin:12px 0 2px 0'>{_chip(labels[c.priority], colors[c.priority])} <b style='color:{theme.TEXT}'>{escape(c.title)}</b></p>"
                        f"<p style='margin:0; color:{theme.TEXT2}'>{escape(c.reason)}</p><ul style='margin:4px 0 0 -20px'>{acts}</ul>"
                        f"<p style='margin:0; color:{theme.TEXT3}; font-size:12px'>Fiche{'s' if len(c.fiches) > 1 else ''} : {', '.join(c.fiches)}</p>")
        body = QLabel("".join(html) or "Rien à signaler aujourd'hui.")
        body.setWordWrap(True)
        body.setTextFormat(Qt.TextFormat.RichText)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(body)
        scroll.setMinimumHeight(360)
        lay.addWidget(QLabel("Ce que le téléphone affiche (les 2 premières en évidence).", objectName="faint"))
        lay.addWidget(scroll)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        bb.rejected.connect(dlg.reject)
        lay.addWidget(bb)
        dlg.exec()

    def _decide(self, status: str):
        f = self.vm.selected
        if not f:
            return
        over = {}
        for key, box in (("conditions", self.edit_cond), ("dosage", self.edit_dose)):
            txt = box.toPlainText().strip()
            if txt:
                over[key] = txt
        self.vm.decide(f, status, self.note.text(), over)

    def render(self):
        done, total = self.vm.progress
        self.bar.setRange(0, max(total, 1))
        self.bar.setValue(done)
        self.bar_label.setText(f"{done} / {total} fiches relues")
        for i, n in enumerate(self.vm.counts()):
            self.filters.button(i).setText(f"{FILTERS[i][0]} ({n})")
        self.filters.button(self.vm.filter).setChecked(True)
        msgs = []
        if self.vm.error:
            msgs.append(self.vm.error)
        if not self.vm.session.can_write:
            msgs.append("Hors ligne : lecture seule. Connecte-toi pour enregistrer tes décisions.")
        elif not self.vm.reviews_available:
            msgs.append("La table des validations n'existe pas encore dans Supabase (migration en attente) : lecture seule.")
        self.banner.setText("<br>".join(msgs))
        self.banner.setVisible(bool(msgs))

        self.list.blockSignals(True)
        self.list.clear()
        for f in self.vm.visible:
            it = QListWidgetItem(f"{STATUS_ICON[f.status]}  {f.titre}\n     {THEME_LABEL.get(f.theme, f.theme)} · preuve {f.niveau_preuve}")
            it.setData(Qt.ItemDataRole.UserRole, f.id)
            it.setForeground(Qt.GlobalColor.white if f.status in ("a_valider", "a_revalider") else Qt.GlobalColor.gray)
            self.list.addItem(it)
            if f.id == self.vm.selected_id:
                self.list.setCurrentItem(it)
        self.list.blockSignals(False)
        self.render_selected()

    def render_selected(self):
        f = self.vm.selected
        has = f is not None and f in self.vm.visible
        self.right.setVisible(has)
        self.list.setVisible(bool(self.vm.visible))
        self.empty.setVisible(not self.vm.visible)
        self.empty.setText("Toutes les fiches de ce filtre sont traitées." if self.vm.fiches else "")
        if not has:
            return
        self.title.setText(f.titre)
        self.detail.setText(fiche_html(f))
        over = f.review.overrides if f.review else {}
        self.edit_cond.setPlainText(str(over.get("conditions", "")))
        self.edit_dose.setPlainText(str(over.get("dosage", "")))
        self.note.setText(f.review.note if f.review else "")
        edit = self.vm.can_write
        for w in (self.ok, self.no, self.edit_cond, self.edit_dose, self.note):
            w.setEnabled(edit)
        self.reset_btn.setVisible(f.review is not None)
        self.reset_btn.setEnabled(edit)
        self.ok.setText("✓ Revalider" if f.status == "a_revalider" else "✓ Valider")

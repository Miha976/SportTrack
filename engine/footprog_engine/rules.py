"""Une fonction par fiche : lit les faits, renvoie un « déclenchement » (Hit) ou None.
Les seuils par défaut sont ceux des fiches ; l'ajustement personnel de dosage est repris dans les actions."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import timedelta
from typing import Callable

from footprog_desktop.models.catalog import CATEGORIES

from .facts import Facts

PRIORITY_RANK = {"high": 0, "normal": 1, "low": 2}
# Avec l'article, pour les phrases (« sur l'ischio », « sur la cheville »).
ZONE_ART = {"ischio": "l'ischio", "adducteur": "l'adducteur / l'aine", "quadriceps": "le quadriceps", "mollet": "le mollet",
            "genou": "le genou", "cheville": "la cheville", "hanche": "la hanche", "dos": "le dos", "pied": "le pied", "autre": "cette zone"}
ZONE_LABEL = {"ischio": "ischio", "adducteur": "adducteur / aine", "quadriceps": "quadriceps", "mollet": "mollet", "genou": "genou",
              "cheville": "cheville", "hanche": "hanche", "dos": "dos", "pied": "pied", "autre": "autre zone"}


@dataclass
class Hit:
    priority: str  # high | normal | low
    category: str  # sleep | load | recovery | program | goal | injury
    title: str
    reason: str
    actions: list[str]
    period: str = "week"  # week | day | month
    metrics: dict = field(default_factory=dict)
    group: str | None = None  # suggestions regroupées en une seule (bloc prévention)


def fmt(x: float | None, digits: int = 1) -> str:
    if x is None:
        return "—"
    s = f"{x:.{digits}f}".rstrip("0").rstrip(".")
    return s.replace(".", ",")


def day_name(d) -> str:
    return ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"][d.weekday()]


Rule = Callable[[Facts, dict], "Hit | None"]
RULES: dict[str, Rule] = {}


def rule(fiche_id: str):
    def deco(fn: Rule) -> Rule:
        RULES[fiche_id] = fn
        return fn
    return deco


def dosage(fiche: dict, short: str) -> str:
    """Ton dosage ajusté s'il existe, sinon la version courte (la fiche complète reste lisible sur le bureau)."""
    return str(fiche.get("_dosage") or short).strip()


# ------------------------------------------------------------------ prévention

@rule("prev.fifa11plus")
def fifa(f: Facts, fiche: dict):
    if f.did("11+", "fifa") or f.in_program("11+", "fifa"):
        return None
    return Hit("normal", "injury", "Échauffement FIFA 11+", "Aucun échauffement 11+ dans ton programme ni dans tes séances des 7 derniers jours.",
               [f"Échauffement 11+ (15–20 min) en début de séance : {dosage(fiche, '2 fois par semaine')}"], group="prevention")


@rule("prev.nordic")
def nordic(f: Facts, fiche: dict):
    if f.did("nordic") or f.in_program("nordic"):
        return None
    if f.pain("ischio") >= 3:  # contre-indication de la fiche
        return None
    prio = "high" if f.injured_before("ischio") else "normal"
    why = "Pas de Nordic dans les 7 derniers jours" + (" alors que l'ischio est une zone déjà touchée." if prio == "high" else ".")
    return Hit(prio, "injury", "Nordic hamstring", why, [f"Nordic dans la séance de renfo la plus éloignée du match : {dosage(fiche, '2–3 séries de 4–6 répétitions lentes')}"], group="prevention")


@rule("prev.copenhague")
def copenhague(f: Facts, fiche: dict):
    if f.did("copenhague") or f.in_program("copenhague") or f.pain("adducteur") >= 3:
        return None
    return Hit("normal", "injury", "Copenhague (adducteurs)", "Pas d'exercice de Copenhague dans les 7 derniers jours.",
               [f"Copenhague dans la séance de renfo : {dosage(fiche, '2–3 séries, niveau adapté')}"], group="prevention")


@rule("prev.chevilles")
def chevilles(f: Facts, fiche: dict):
    if not f.injured_before("cheville") or f.did("équilibre", "equilibre", "proprio", "unipodal") \
            or f.in_program("équilibre", "equilibre", "proprio", "unipodal"):
        return None
    return Hit("normal", "injury", "Équilibre / chevilles", "Antécédent à la cheville et pas de travail d'équilibre cette semaine.",
               [f"Équilibre unipodal ou réceptions de sauts : {dosage(fiche, '10 min, 2 fois par semaine')}"], group="prevention")


@rule("prev.antecedents")
def antecedents(f: Facts, fiche: dict):
    if f.injuries:
        return None
    return Hit("low", "injury", "Renseigne tes antécédents de blessures",
               "Une blessure passée est le principal facteur de récidive : le coach s'en sert pour choisir la prévention.",
               ["Téléphone → Réglages → Antécédents de blessures : zone, mois, jours d'arrêt, rééducation"], period="month")


@rule("prev.vitesse")
def vitesse(f: Facts, fiche: dict):
    dtm = f.days_to_match()
    if dtm is None or dtm > 7 or f.categories_7d & {"appuis", "fractionne"} or f.pain("ischio") >= 3:
        return None
    return Hit("low", "program", "Un peu de vitesse avant le match",
               f"Aucune séance rapide depuis 7 jours et un match dans {dtm} jour{'s' if dtm > 1 else ''}.",
               [f"Accélérations progressives de 20–30 m dans la séance la plus éloignée du match : {dosage(fiche, '4 à 6')}"])


@rule("prev.sommeil")
def sommeil(f: Facts, fiche: dict):
    if f.sleep_avg_7d_h is None or f.sleep_avg_7d_h >= 7 or f.nights_7d < 3:
        return None
    soon = [d for d in f.plan[:3] if d.intense or d.match]
    if not soon:
        return None
    d = soon[0]
    what = "le match" if d.match else f"la séance intense ({', '.join(d.titles)})"
    return Hit("normal", "sleep", "Sommeil court avant un effort intense",
               f"Moyenne de {fmt(f.sleep_avg_7d_h)} h sur 7 nuits, et {what} {day_name(d.date)}.",
               ["Allège la prochaine séance intense (volume −30 %)", "Vise une nuit plus longue la veille : coucher 30–45 min plus tôt"],
               period="day", metrics={"sleep_avg_7d_h": f.sleep_avg_7d_h})


@rule("prev.douleur")
def douleur(f: Facts, fiche: dict):
    p = f.worst_pain
    if not p or p["intensity"] < 4:
        return None
    z = ZONE_LABEL.get(p["zone"], p["zone"])
    art = ZONE_ART.get(p["zone"], "cette zone")
    soon = next((d for d in f.plan[:3] if d.intense), None)
    adapt = [f"{', '.join(soon.titles)} de {day_name(soon.date)} : passe-le en séance modérée ou remplace-le"] if soon else []
    if p["intensity"] >= 6:
        return Hit("high", "injury", f"Douleur {z} {p['intensity']}/10 : stop aux efforts intenses",
                   "Douleur importante notée ce matin (zone rouge).",
                   ["Pas de sprint, de fractionné ni d'exercice excentrique aujourd'hui", *adapt,
                    "Si la douleur augmente à l'effort, modifie ta foulée ou dure 2–3 jours : consulte un kiné ou un médecin"],
                   period="day", metrics={"zone": p["zone"], "intensity": p["intensity"]})
    return Hit("normal", "injury", f"Gêne {z} {p['intensity']}/10 : allège",
               "Gêne modérée notée ce matin (zone orange).",
               [*(adapt or ["Réduis l'intensité et le volume de la prochaine séance"]), f"Pas de sprint ni de travail excentrique à fond sur {art}"],
               period="day", metrics={"zone": p["zone"], "intensity": p["intensity"]})


@rule("prev.bienetre")
def bienetre(f: Facts, fiche: dict):
    if f.wellness_today is None or len(f.wellness_scores) < 10:
        return None  # il faut une référence personnelle (≈ 2 semaines de saisies)
    hist = [s for d, s in f.wellness_scores if d < f.today]
    today = next((s for d, s in f.wellness_scores if d == f.today), None)
    if today is None or not hist:
        return None
    ref = sum(hist) / len(hist)
    if today > ref - 3:
        return None
    return Hit("normal", "recovery", "Forme du matin en dessous de ta normale",
               f"Bien-être {today}/20 ce matin contre {fmt(ref)}/20 en moyenne sur 4 semaines.",
               ["Allège la séance du jour ou remplace-la par de la récupération"], period="day", metrics={"score": today, "ref": round(ref, 1)})


@rule("prev.problemes_sante")
def gene_recurrente(f: Facts, fiche: dict):
    worst = None
    for zone, days in f.pain_days_7d.items():
        if len({d for d, _ in days}) >= 3:
            days = sorted(days)
            rising = days[-1][1] >= days[0][1]
            cand = (rising, len(days), zone, days)
            worst = max(worst, cand) if worst else cand
    if not worst:
        return None
    rising, n, zone, days = worst
    z = ZONE_LABEL.get(zone, zone)
    art = ZONE_ART.get(zone, "cette zone")
    if rising:
        return Hit("high", "injury", f"Gêne {z} qui ne passe pas", f"Notée {n} jours sur les 7 derniers, sans baisser ({days[0][1]} → {days[-1][1]}/10).",
                   ["Demande un avis (kiné ou médecin)", f"En attendant, pas d'effort qui sollicite {art} à fond"], metrics={"zone": zone, "days": n})
    return Hit("normal", "injury", f"Gêne {z} qui revient", f"Notée {n} jours sur les 7 derniers ({days[0][1]} → {days[-1][1]}/10).",
               [f"Priorise la prévention pour {art}", "Allège les efforts qui réveillent la gêne"], metrics={"zone": zone, "days": n})


# ------------------------------------------------------------------ charge

@rule("charge.srpe")
def srpe(f: Facts, fiche: dict):
    if not f.missing_rpe:
        return None
    r = f.missing_rpe[0]
    label = r.get("title") or CATEGORIES.get(r["category"], (r["category"],))[0]
    return Hit("low", "load", "Note l'effort de ta séance", f"« {label} » du {r['date'].strftime('%d/%m')} n'a pas de note d'effort (RPE).",
               ["Ouvre la séance et note l'effort réel de 1 à 10 : il sert au calcul de ta charge"], period="day")


@rule("charge.monotonie")
def monotonie(f: Facts, fiche: dict):
    if f.monotony is None or f.training_days_7d < 4 or f.monotony <= 2:
        return None
    return Hit("normal", "load", "Semaine trop uniforme", f"Monotonie {fmt(f.monotony, 2)} sur 7 jours ({f.training_days_7d} jours d'entraînement).",
               ["Rends une séance moyenne vraiment facile (RPE ≤ 3) ou prends un jour de repos", "Garde la séance clé intense"],
               metrics={"monotony": f.monotony})


@rule("charge.hausse_brutale")
def hausse(f: Facts, fiche: dict):
    if not f.load_prev3_avg:
        return None
    ratio = f.load_7d / f.load_prev3_avg
    if ratio <= 1.3:
        return None
    prio = "high" if ratio > 1.5 else "normal"
    return Hit(prio, "load", "Charge en forte hausse" if prio == "high" else "Charge en hausse",
               f"{int(f.load_7d)} sur 7 jours contre {int(f.load_prev3_avg)} en moyenne les 3 semaines d'avant (×{fmt(ratio, 2)}).",
               ["Retire ou raccourcis une séance perso pour revenir sous +30 %", "Pas de nouvelle séance intense cette semaine"],
               metrics={"ratio": round(ratio, 2)})


@rule("charge.acwr")
def acwr(f: Facts, fiche: dict):
    vals = [v for v in (f.acwr, f.acwr_ewma) if v is not None]
    if not vals or max(vals) < 1.3:
        return None
    top = max(vals)
    prio = "high" if top >= 1.5 else "normal"
    if prio == "normal" and (f.pain("ischio") >= 3 or (f.worst_pain or {}).get("intensity", 0) >= 3):
        prio = "high"  # renforcée par une douleur
    return Hit(prio, "load", "Pic de charge", f"Ratio aigu/chronique {fmt(f.acwr, 2)} (pondéré : {fmt(f.acwr_ewma, 2)}).",
               ["Vigilance : n'ajoute pas de séance intense", "Si tu te sens fatigué ou gêné : remplace une séance intense par une séance facile"],
               metrics={"acwr": f.acwr, "acwr_ewma": f.acwr_ewma})


@rule("charge.sous_charge")
def sous_charge(f: Facts, fiche: dict):
    s = f.acwr_series_10d
    if len(s) < 10 or any(v is None or v >= 0.8 for v in s) or f.deload_week:
        return None
    if (f.worst_pain or {}).get("intensity", 0) >= 4:
        return None
    return Hit("low", "load", "Charge en baisse depuis 10 jours", f"Ratio aigu/chronique sous 0,8 depuis 10 jours (aujourd'hui {fmt(f.acwr, 2)}).",
               ["Remonte progressivement : +1 séance courte ou +10–20 % de durée la semaine prochaine"])


@rule("charge.post_match")
def post_match(f: Facts, fiche: dict):
    if not f.last_match:
        return None
    for d in f.plan[:3]:
        gap = (d.date - f.last_match).days
        if gap in (1, 2) and d.intense:
            return Hit("normal", "program", "Séance intense trop proche du match",
                       f"{', '.join(d.titles)} prévu {day_name(d.date)}, {gap} jour{'s' if gap > 1 else ''} après le match.",
                       ["J+1 : récupération active 20–30 min", "J+2 : séance facile ; l'intensité à partir de J+3"], period="day")
    return None


@rule("charge.microcycle")
def microcycle(f: Facts, fiche: dict):
    for d in f.plan:
        if not d.intense:
            continue
        nxt = d.date + timedelta(days=1)
        wd = d.date.weekday()
        if f.match_day is not None and f.match_day in ((wd + 1) % 7, (wd + 2) % 7):
            gap = (f.match_day - wd) % 7
            return Hit("normal", "program", "Séance intense trop près du match",
                       f"{', '.join(d.titles)} {day_name(d.date)}, {'veille' if gap == 1 else 'avant-veille'} du match.",
                       ["Déplace la séance intense à J-4 ou J-3", "J-1 : activation légère de 20–30 min seulement"])
        if nxt.weekday() in f.club_days:
            return Hit("low", "program", "Séance intense la veille du club",
                       f"{', '.join(d.titles)} {day_name(d.date)}, veille de l'entraînement club.",
                       ["Garde au moins 24 h d'écart (séance tôt dans la journée) ou allège-la"])
    return None


@rule("charge.decharge")
def decharge(f: Facts, fiche: dict):
    if f.deload_week:
        return Hit("low", "load", "Semaine de décharge", f"Semaine {f.program_week} du programme : volume réduit à 60 %.",
                   ["Baisse la durée, pas l'intensité : garde les séances clés rapides"])
    return None

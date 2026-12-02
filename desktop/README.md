# FootProg — client bureau (Python)

Client d'analyse et de planification, complémentaire de l'appli téléphone. Il lit les **mêmes données** (compte Supabase) : ce que tu saisis sur le téléphone apparaît ici après « Actualiser ».

- **PySide6** (Qt officiel, LGPL), architecture MVVM comme le client React :
  `models/` (tables pandas) · `services/` (compte, sources de données, calculs) · `viewmodels/` (QObject + signaux) · `views/` (widgets).
- Connexion **par code e-mail**, comme sur le téléphone. La session est gardée sur le PC (dossier utilisateur de l'appli, pas dans le dépôt) et rafraîchie automatiquement.
- Accès via l'API Supabase **avec ta session** : les mêmes règles RLS s'appliquent, tu ne vois que tes données. Aucune clé secrète n'est nécessaire ici.
- Mode **hors ligne** : ouvrir une sauvegarde JSON exportée depuis l'appli.

## Lancer

```bash
cd desktop
python -m venv .venv
# Windows : .venv\Scripts\activate   — macOS/Linux : source .venv/bin/activate
pip install -r requirements.txt
python -m footprog_desktop                    # compte
python -m footprog_desktop --backup sauvegarde.json   # hors ligne
```

## Tests

```bash
pip install pytest  # PyYAML est dans requirements.txt (fiches du coach)
python -m pytest tests        # interface testée hors écran (QT_QPA_PLATFORM=offscreen)
```

## Feuille de route

1. Socle : connexion, lecture des tables, vue d'ensemble ✅
2. Progression : charge hebdo par type, ratio aigu/chronique, nuits, objectifs ✅
3. Programme : générateur (aperçu avant création), édition de la semaine type, activation, duplication ✅
4. Objectifs (création, mesures, clôture auto) et import montre (GPX/TCX/FIT, sommeil CSV, détection des doublons) ✅
5. Coach · fiches : relecture des fiches expertes (valider, rejeter, ajuster) ✅
6. Moteur de suggestions v1 : exécute les fiches validées à chaque chargement, envoie les suggestions au téléphone ✅
7. Plus tard : moteur hébergé (VPS) pour réagir sans le PC, seuils ajustables, couche « coach » rédigée

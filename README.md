# FootProg — entraînement perso du footballeur amateur

📱 **App téléphone (hors ligne, installable)** : https://miha976.github.io/SportTrack/

Application locale pour **planifier**, **suivre** et **mesurer** ton entraînement individuel (footing, fractionné, renfo, appuis, technique au mur), ta **récupération** et ton **sommeil**, avec import des données de montre.

- **Frontend** : React 19 + TypeScript (Vite), architecture **MVVM**, Recharts, lucide-react
- **Backend** : Python **FastAPI** + SQLAlchemy 2 + **SQLite** (un fichier `backend/footprog.db`, rien à installer)
- **Version téléphone** : même front, sans serveur (IndexedDB ou base de l'artefact claude.ai), installable en PWA hors ligne — voir plus bas

![Accueil](docs/capture-accueil.png)

## Lancer

Prérequis : Python ≥ 3.10, Node ≥ 20.

```bash
./start.sh          # macOS / Linux
start.bat           # Windows
```

Puis ouvre http://localhost:5173. Doc interactive de l'API : http://localhost:8000/docs

Lancement manuel :

```bash
cd backend && python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m app.seed --demo          # optionnel : 6 semaines de données fictives (EFFACE la base)
uvicorn app.main:app --reload --port 8000

cd frontend && npm install && npm run dev
```

Pour repartir de zéro : supprime `backend/footprog.db` (la bibliothèque d'exercices est recréée au démarrage).

## Version téléphone (sans serveur)

Le même front, mais la couche données tourne **dans le navigateur** : le générateur, les calculs de charge et de forme, et les imports GPX/TCX/FIT/CSV sont portés en TypeScript (`frontend/src/services/local/`). Seuls les repositories changent : les ViewModels et les vues sont identiques, c'est l'intérêt du MVVM.

```bash
cd frontend
npm run dev:mobile      # test sur le réseau local (ouvre l'URL « Network » sur ton téléphone)
npm run build:mobile    # → dist-mobile/ : un seul index.html + manifest + service worker
```

**Mise en ligne (GitHub Pages, source « GitHub Actions »)** : chaque push sur `main` lance `.github/workflows/pages.yml`, qui construit `frontend/dist-mobile/` et le publie sur https://miha976.github.io/SportTrack/ (aucun fichier compilé dans le dépôt). Ouvre l'URL sur ton téléphone, puis :
- Android (Chrome) : menu ⋮ → *Ajouter à l'écran d'accueil* / *Installer l'application* ;
- iPhone (Safari) : bouton Partager → *Sur l'écran d'accueil*.

Une fois ouverte une première fois, l'app fonctionne **hors ligne** (service worker).

**Stockage** (choisi automatiquement, `services/local/store.ts`) :
| Contexte | Où vont les données |
|---|---|
| Artefact claude.ai | Base privée de l'artefact, liée à ton compte → mêmes données sur téléphone et ordinateur |
| PWA / navigateur | IndexedDB de l'appareil (hors ligne) |
| Rien de disponible | Mémoire (non conservé, signalé dans l'app) |

**Compte FootProg (Supabase)** — onglet **Réglages** → *Compte FootProg* : e-mail, puis code à 6 chiffres reçu par e-mail (pas de mot de passe). Les données de l'appareil sont envoyées dans les tables Supabase à la première connexion, puis synchronisées comme ci-dessous (même fusion à 3 voies, écarts écrits table par table). L'app reste utilisable hors ligne. Schéma et règles d'accès : `supabase/migrations/`, appliqués automatiquement par l'intégration GitHub de Supabase à chaque push sur `main`. Le compte est prioritaire sur la synchro GitHub.

**Synchronisation entre appareils (GitHub privé)** — onglet **Montre** → *Synchronisation entre appareils* :
1. Crée un dépôt **privé** vide (ex. `SportTrack-data`).
2. Crée un jeton *fine-grained* (Settings → Developer settings → Personal access tokens → Fine-grained) limité à ce dépôt, permission **Contents : Read and write**.
3. Dans l'app, sur chaque appareil : compte, dépôt, jeton → *Connecter et synchroniser*.

Les données sont dans `data.json` (même format que la sauvegarde). Synchro au démarrage, ~4 s après chaque modification, au retour du réseau, au retour au premier plan et toutes les 2 min. Fusion **à 3 voies** par enregistrement (`services/local/sync/merge.ts`) : les modifs faites sur des appareils différents s'additionnent ; une suppression ne l'emporte pas sur une modification ; même élément modifié des deux côtés → la version de l'appareil qui synchronise gagne (signalé). Écriture conditionnelle au `sha` : si un autre appareil a écrit entre-temps (409), on relit et on refusionne. Le jeton reste dans le navigateur (localStorage) ; un dépôt public est refusé. Non proposé dans la version claude.ai, déjà synchronisée par le compte Claude.

Onglet **Montre** → *Mes données* : exporter, copier ou restaurer une sauvegarde JSON, charger la démo, tout effacer. En mode appareil, exporte une sauvegarde régulièrement : vider les données du navigateur efface tout.

## Répartition mobile (React) / bureau (Python, dossier `desktop/`)

La version téléphone passe en **mode léger** (`VITE_UI=lite`, dans `.env.mobile`) : saisie et jour J uniquement.

| Reste sur mobile | Passe sur le client bureau (Python) |
|---|---|
| **Aujourd'hui** : forme du jour, séance(s) du jour (détail + « J'ai fait »), semaine, saisie rapide (séance, nuit, sieste, mesure) | Tuiles de stats, programme complet (générateur, semaine type, progression) |
| **Séances** : saisie + 14 derniers jours | Historique complet, filtres, données montre importées |
| **Sommeil** : saisie nuit / sieste, conseils, 7 derniers jours | Graphiques (durée, phases, VFC, FC repos), régularité, dette |
| **Objectifs** : progression + ajout de mesure | Création, édition, archivage, courbes |
| **Réglages** : sauvegarde, synchro, affichage | Récupération (charge), Progression, imports montre |

Transition : les écrans « bureau » sont **masqués, pas supprimés**. *Réglages → Afficher tous les modules* les réaffiche sur l'appareil ; ils seront retirés du code module par module quand le client Python les reprendra. La version ordinateur (`npm run dev`, FastAPI) reste complète.

## Contrats et suggestions

- `frontend/src/services/contracts.ts` : interfaces des repositories, séparées **mobile** (ce que les 4 onglets utilisent) / **bureau** (écrans masqués). HTTP et local sont vérifiés à la compilation.
- Modèle `Suggestion` (règle, raison chiffrée, actions, statut `new → seen → accepted | dismissed`) : point de contact avec le futur moteur Python. En attendant, un moteur local (`services/local/suggestions.ts`) applique les règles sommeil, forme du jour et charge.
- Détail des champs, règles de réconciliation et ébauche de table SQL : [`docs/contrats.md`](docs/contrats.md).

## Modules (une couleur par module)

| Module | Couleur | Ce qu'il fait |
|---|---|---|
| Tableau de bord | vert citron | Forme du jour, séance du jour (validation en 1 clic), semaine, objectifs |
| Objectifs | ambre | Objectifs **auto** (séances/sem., km, minutes par type, sommeil moyen) ou **manuels** (VMA, sprint 30 m, contrôles au mur en 60 s, gainage, jongles…) avec historique et courbe |
| Programme | bleu | **Générateur sur mesure** + semaine type éditable, progression +x %/sem., semaine allégée, suivi du réalisé |
| Séances | orange | Journal complet (perso, club, match), RPE, FC, distance, champs spécifiques (contrôles réussis/tentés, répétitions) |
| Récupération | vert | Score de forme, charge aiguë/chronique et ratio, routine de récup à cocher |
| Sommeil | violet | Saisie (coucher/réveil → durée auto), phases, VFC, FC repos, dette et régularité |
| Progression | cyan | Volume par type, charge, respect du programme, distance, allure footing, sommeil, courbes des tests |
| Montre & import | rose | Import **GPX / TCX / FIT** (activités) et **CSV** (sommeil), doublons ignorés |

## Logique métier

**Générateur de programme** (`backend/app/services/generator.py`) — à partir de tes jours dispo, jours de club, jour de match, priorités et niveau :
- J+1 match → récupération ; J-1 → activation technique légère ;
- séances intenses (fractionné, appuis) jamais consécutives, ni collées à un entraînement club, placées le plus loin possible du match ;
- volume hebdo plafonné selon le niveau ; ce qui ne rentre pas devient un **complément court** greffé à une séance légère, sinon une note t'explique pourquoi.

**Charge** = durée × RPE (méthode sRPE). Aiguë = 7 jours, chronique = moyenne hebdo sur 28 jours, ratio repère 0,8 – 1,3. Indicateur utile pour repérer les hausses brutales, discuté scientifiquement comme prédicteur de blessure.

**Forme du jour** (0-100) : base 70, ajustée par la durée/qualité du sommeil, la VFC et la FC de repos vs ta moyenne, le ratio de charge et l'intensité de la veille. Chaque facteur est affiché.

## Architecture MVVM (frontend)

```
src/
  models/        M  types du domaine, catalogue (couleurs, libellés), utilitaires de dates
  services/         client HTTP + repositories (seul accès à l'API)
  viewmodels/    VM hooks useXxxViewModel : état, données dérivées, commandes
  views/         V  pages + composants, aucun appel réseau, uniquement le VM
```

Chaque page consomme un seul ViewModel (`const vm = useGoalsViewModel()`), qui orchestre les repositories et expose l'état et les commandes. Les vues restent déclaratives et testables séparément.

## Montre

Aujourd'hui : import de fichiers (exemples dans `docs/exemples/`). Les parseurs de `services/importers.py` produisent un format neutre : brancher plus tard l'API d'un constructeur (ou Strava) revient à écrire un adaptateur qui renvoie ces mêmes dictionnaires puis réutilise la route d'import. Avant d'acheter, vérifie que la montre exporte en FIT/TCX ou propose une API ouverte, et qu'elle mesure VFC + sommeil.

## API (extrait)

`GET /api/stats/dashboard` · `GET /api/stats/weekly?weeks=12` · `GET /api/stats/load` · `CRUD /api/goals` (+ `/measurements`) · `CRUD /api/programs` (+ `/generate`, `/planning`, `/sessions`) · `CRUD /api/sessions` · `CRUD /api/sleep` · `POST /api/import/activity|sleep` · `GET /api/exercises`

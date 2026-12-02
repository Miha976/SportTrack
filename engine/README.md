# Moteur de suggestions FootProg — base de connaissances

Le moteur fonctionne comme un préparateur physique en trois couches :

1. **Faits** : des indicateurs calculés sur tes données (charge, ratio aigu/chronique, monotonie, sommeil,
   jours avant/après match, bien-être, douleur…).
2. **Fiches expertes** (`knowledge/*.yaml`) : chaque fiche traduit une source scientifique en règle exécutable,
   avec principe, conditions, action, dosage, contre-indications, niveau de preuve et références.
3. **Coach** (optionnel, plus tard) : rédige un avis priorisé à partir des faits et des fiches déclenchées,
   sans pouvoir inventer d'action hors de la liste autorisée.

## Format d'une fiche

| Champ | Rôle |
|---|---|
| `id` | identifiant stable (`theme.nom`) |
| `theme` | `prevention`, `charge`… |
| `titre`, `principe` | résumé rédigé (pas de citation longue) |
| `chiffres` | résultats clés des sources, avec intervalle de confiance quand il existe |
| `applicable_si` | contexte d'application en langage clair |
| `faits_requis` | données nécessaires (voir tableau ci-dessous) |
| `conditions` | brouillon des déclencheurs, à transformer en code une fois la fiche validée |
| `action` | `type` parmi la liste autorisée + `detail` |
| `dosage`, `contre_indications`, `limites` | garde-fous |
| `niveau_preuve` | **A** méta-analyses d'essais randomisés · **B** essai randomisé ou cohortes solides / consensus · **C** observationnel, pratique d'experts ou contesté |
| `sources` | référence + lien |
| `statut` | toujours `a_valider` dans le dépôt : la décision est personnelle (voir ci-dessous) |

Types d'actions autorisés : `info`, `questionnaire`, `ajouter_echauffement`, `ajouter_exercice`,
`modifier_seance`, `alleger_seance`, `alleger_semaine`, `decharge`, `alerte_consulter`.

## Validation

La relecture se fait dans le client bureau, écran **Coach · fiches**. Chaque décision est enregistrée dans la
table Supabase `knowledge_reviews` (une ligne par fiche et par utilisateur) avec :
- `status` : `validee` ou `rejetee` ;
- `fiche_hash` : empreinte du contenu relu — si la fiche est modifiée dans le dépôt, elle repasse **à revalider** ;
- `overrides` : ajustements personnels (`conditions`, `dosage`) que le moteur utilisera à la place du texte de base ;
- `note` : la raison de la décision.

Le moteur n'exécute que les fiches validées et à jour.

## Faits disponibles et manquants

| Fait | État |
|---|---|
| séances, durées, RPE, charge, ACWR (moyennes glissantes), sommeil, siestes, jours club/match, programme | **disponible** |
| ACWR en moyennes pondérées (EWMA), monotonie, variation hebdo | à calculer (données déjà là) |
| exercices réellement faits (Nordic, Copenhague, équilibre, échauffement 11+) | **disponible** : cases cochées en validant une séance (`workouts.exercises_done`) |
| bien-être du matin (sommeil, énergie, muscles, stress — 1 à 5, 5 = très bien) | **disponible** : carte du matin sur Aujourd'hui (`wellness`) |
| douleur (zone, côté, 0–10, évolution par rapport à la veille) | **disponible** : dans la même carte (`wellness.pains`) |
| antécédents de blessures | **disponible** : Réglages (`injuries`) |
| point hebdo sur les gênes (OSTRC) | remplacé par la détection d'une gêne qui revient plusieurs jours de suite |

Le moteur ne pose jamais de diagnostic : toute douleur « rouge » mène à une recommandation de consulter.

"""Configuration. L'URL et la clé « publishable » sont publiques par nature : ce sont les règles RLS
de la base qui protègent les données. Surchargeables par variables d'environnement."""
import os
from pathlib import Path

from platformdirs import user_data_dir

SUPABASE_URL = os.environ.get("FOOTPROG_SUPABASE_URL", "https://ujvpmsveijnbvngltnio.supabase.co")
SUPABASE_PUBLISHABLE_KEY = os.environ.get("FOOTPROG_SUPABASE_KEY", "sb_publishable_02Ro4SVbi9u6G4PAGR4mZg_U0TsGaVj")

# Dossier de l'appli (session de connexion). Jamais dans le dépôt.
DATA_DIR = Path(os.environ.get("FOOTPROG_DATA_DIR", user_data_dir("FootProg", "FootProg")))

# Base de connaissances du moteur (fiches YAML du dépôt).
KNOWLEDGE_DIR = Path(os.environ.get("FOOTPROG_KNOWLEDGE_DIR", Path(__file__).resolve().parents[2] / "engine" / "knowledge"))

# Tables lues (mêmes noms que supabase/migrations).
TABLES = ("exercises", "goals", "goal_measurements", "programs", "program_sessions", "workouts", "sleep_entries", "suggestions", "wellness", "injuries", "knowledge_reviews")

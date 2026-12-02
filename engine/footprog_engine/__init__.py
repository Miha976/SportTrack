"""Moteur de suggestions FootProg : applique les fiches validées (engine/knowledge) aux données de l'utilisateur.

Version 1 : exécuté par le client bureau avec la session de l'utilisateur (aucune clé secrète).
Les calculs de base (charge, programmes) viennent de footprog_desktop pour donner les mêmes chiffres partout."""
from .run import Candidate, compute, reconcile

__all__ = ["Candidate", "compute", "reconcile"]

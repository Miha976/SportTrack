# Tests du schéma

PostgreSQL local (PGlite) + imitation minimale de Supabase (schéma `auth`, rôles, `auth.uid()`).
Vérifie : contraintes, une nuit par jour, isolation entre utilisateurs (RLS), références croisées refusées,
bibliothèque d'exercices commune, unicité des suggestions, `updated_at`, suppressions en cascade.

```bash
cd supabase/tests && npm i @electric-sql/pglite && node schema.test.mjs
```

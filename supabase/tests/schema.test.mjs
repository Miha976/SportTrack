import { PGlite } from '@electric-sql/pglite'
import { readFileSync } from 'fs'
const db = new PGlite()
let fail = 0
const check = (n, c, x = '') => { console.log(`${c ? '✓' : '✗'} ${n} ${x}`); if (!c) fail++ }
const A = '11111111-1111-1111-1111-111111111111', B = '22222222-2222-2222-2222-222222222222'
// Imitation minimale de Supabase : schéma auth, rôles, auth.uid()
await db.exec(`
  create role anon nologin; create role authenticated nologin;
  create schema auth; create table auth.users (id uuid primary key);
  create function auth.uid() returns uuid language sql stable as $$ select nullif(current_setting('request.jwt.claim.sub', true), '')::uuid $$;
  grant usage on schema auth to anon, authenticated; grant execute on function auth.uid() to anon, authenticated;
  grant usage on schema public to anon, authenticated;
  insert into auth.users values ('${A}'), ('${B}');`)
import { readdirSync } from 'fs'
const dir = new URL('../migrations/', import.meta.url)
for (const f of readdirSync(dir).filter((x) => x.endsWith('.sql')).sort()) await db.exec(readFileSync(new URL(f, dir), 'utf8'))
check('migrations appliquées sans erreur', true)
const as = async (uid, sql) => {
  await db.exec(`reset role; select set_config('request.jwt.claim.sub', '${uid ?? ''}', false); set role ${uid ? 'authenticated' : 'anon'};`)
  try {
    let last
    for (const stmt of sql.split(/;\s*/).filter((x) => x.trim())) last = await db.query(stmt)
    return { rows: last.rows }
  } catch (e) { return { error: e.message } } finally { await db.exec('reset role') }
}
// A crée des données (ids fournis par l'appareil, comme la synchro)
let r = await as(A, `insert into goals (id, title, metric, target_value) values (25, 'Dormir 8 h', 'sleep_avg_h', 8) returning user_id`)
check('A crée un objectif (id fourni), user_id rempli automatiquement', r.rows?.[0]?.user_id === A, r.error ?? '')
r = await as(A, `insert into sleep_entries (id, date, kind, bedtime, wake_time, duration_min, quality, awakenings) values (179601613145820, '2026-11-30', 'night', '22:30', '04:30', 360, 3, 3) returning id`)
check('grand identifiant appareil (< 2^53) accepté', String(r.rows?.[0]?.id) === '179601613145820', r.error ?? '')
r = await as(A, `insert into sleep_entries (date, kind, duration_min) values ('2026-11-30', 'nap', 25), ('2026-11-30', 'nap', 20) returning id`)
check('plusieurs siestes le même jour', r.rows?.length === 2, r.error ?? '')
r = await as(A, `insert into sleep_entries (date, kind, duration_min) values ('2026-11-30', 'night', 400)`)
check('2e nuit le même jour refusée', !!r.error)
r = await as(A, `insert into sleep_entries (date, kind, bedtime, duration_min) values ('2026-11-29', 'night', '23h', 400)`)
check('format d’heure invalide refusé', !!r.error)
r = await as(A, `insert into programs (id, name, start_date) values (500, 'Prépa', '2026-11-30'); insert into program_sessions (id, program_id, day_of_week, category, title) values (501, 500, 2, 'fractionne', '30/30') returning id`)
check('programme + séance type', !r.error, r.error ?? '')
r = await as(A, `update programs set collective_days = '{1,4}', match_day = 6 where id = 500 returning collective_days, match_day`)
check('jours club et match enregistrés avec le programme', JSON.stringify(r.rows?.[0]?.collective_days) === '[1,4]' && r.rows?.[0]?.match_day === 6, r.error ?? '')
r = await as(A, `update programs set collective_days = '{7}' where id = 500`)
check('jour club hors 0-6 refusé', !!r.error)
r = await as(A, `insert into wellness (date, sleep, energy, muscles, mood, pains) values ('2026-12-02', 4, 3, 2, 4, '[{"zone":"ischio","side":"droite","intensity":3,"trend":"mieux"}]') returning user_id, pains`)
check('bien-être enregistré avec ses douleurs', r.rows?.[0]?.user_id === A && r.rows?.[0]?.pains?.[0]?.zone === 'ischio', r.error ?? '')
r = await as(A, `insert into wellness (date, sleep) values ('2026-12-02', 6)`)
check('note de bien-être hors 1-5 refusée', !!r.error)
r = await as(B, `select count(*)::int as n from wellness`)
check('bien-être invisible pour un autre compte', r.rows?.[0]?.n === 0, r.error ?? '')
r = await as(A, `insert into injuries (zone, side, date, days_out, rehab) values ('ischio', 'droite', '2025-03-01', 21, true) returning id`)
check('antécédent enregistré', !!r.rows?.[0]?.id, r.error ?? '')
r = await as(A, `insert into injuries (zone, date) values ('coude', '2025-03-01')`)
check('zone inconnue refusée', !!r.error)
r = await as(A, `update workouts set exercises_done = '{"Nordic hamstring","Gainage"}' where true returning exercises_done`)
check('exercices faits enregistrés sur la séance', !r.error, r.error ?? '')
r = await as(A, `insert into knowledge_reviews (fiche_id, status, fiche_hash, overrides) values ('prev.nordic', 'validee', 'abc', '{"dosage":"1 série"}') returning user_id`)
check('validation de fiche enregistrée', r.rows?.[0]?.user_id === A, r.error ?? '')
r = await as(A, `insert into knowledge_reviews (fiche_id, status, fiche_hash) values ('prev.nordic', 'rejetee', 'abc')`)
check('une seule validation par fiche', !!r.error)
r = await as(B, `insert into knowledge_reviews (fiche_id, status, fiche_hash) values ('prev.nordic', 'rejetee', 'abc') returning id`)
check('chaque compte valide pour lui', !!r.rows?.[0]?.id, r.error ?? '')
r = await as(A, `insert into knowledge_reviews (fiche_id, status, fiche_hash) values ('x', 'peut-etre', 'abc')`)
check('statut inconnu refusé', !!r.error)
r = await as(A, `insert into workouts (date, category, duration_min, rpe, program_session_id) values ('2026-12-02', 'fractionne', 40, 8, 501) returning id`)
check('séance réalisée liée à la séance type', !r.error, r.error ?? '')
// Isolation
r = await as(B, `select count(*)::int n from goals`)
check('B ne voit pas les objectifs de A', r.rows?.[0]?.n === 0)
r = await as(B, `update sleep_entries set quality = 1 returning id`)
check('B ne peut pas modifier le sommeil de A', r.rows?.length === 0)
r = await as(B, `insert into goals (title, metric, target_value, user_id) values ('pirate', 'manual', 1, '${A}')`)
check('B ne peut pas écrire au nom de A', !!r.error)
r = await as(B, `insert into goals (id, title, metric, target_value) values (900, 'B', 'manual', 1); insert into goal_measurements (goal_id, date, value) values (25, '2026-12-01', 7)`)
check('B ne peut pas ajouter une mesure à l’objectif de A', !!r.error && /autre utilisateur/.test(r.error), `(${r.error})`)
r = await as(B, `insert into workouts (date, category, duration_min, program_session_id) values ('2026-12-02', 'footing', 30, 501)`)
check('B ne peut pas lier sa séance au programme de A', !!r.error && /autre utilisateur|row-level/.test(r.error), `(${r.error})`)
r = await as(null, `select count(*)::int n from goals`)
check('visiteur non connecté : aucun accès', !!r.error)
// Bibliothèque
r = await as(B, `select count(*)::int n from exercises`)
check('bibliothèque commune lisible (24 exercices)', r.rows?.[0]?.n === 24)
r = await as(B, `update exercises set name = 'x' where id = 1 returning id`)
check('bibliothèque commune non modifiable', r.rows?.length === 0)
r = await as(B, `insert into exercises (name, category) values ('Mon exo', 'appuis') returning id`)
check('exercice perso : id après la bibliothèque', Number(r.rows?.[0]?.id) >= 1000, r.error ?? '')
// Suggestions : clé unique par utilisateur
r = await as(A, `insert into suggestions (key, rule, source, category, priority, title, reason) values ('sleep.duration:2026-11-30','sleep.duration','local-rules','sleep','normal','t','r'), ('sleep.duration:2026-11-30','sleep.duration','local-rules','sleep','normal','t','r')`)
check('suggestion : clé unique par utilisateur', !!r.error)
r = await as(B, `insert into suggestions (key, rule, source, category, priority, title, reason) values ('sleep.duration:2026-11-30','sleep.duration','local-rules','sleep','normal','t','r') returning id`)
check('même clé pour un autre utilisateur : permise', !r.error, r.error ?? '')
// updated_at
r = await as(A, `update goals set target_value = 7.5 where id = 25 returning (updated_at > created_at) as touched`)
check('updated_at mis à jour', r.rows?.[0]?.touched === true)
// Suppression en cascade
r = await as(A, `delete from programs where id = 500; select program_session_id from workouts`)
check('programme supprimé → séances types supprimées, séance réalisée gardée (lien vidé)', r.rows?.[0]?.program_session_id === null, r.error ?? '')
process.exit(fail)

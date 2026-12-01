-- Calendrier fixe du joueur, gardé avec le programme pour l'afficher dans la semaine type
-- (entraînements club et match ne sont pas des séances du programme).
alter table public.programs
  add column collective_days int[] not null default '{}'
    check (collective_days <@ array[0, 1, 2, 3, 4, 5, 6]),
  add column match_day int check (match_day between 0 and 6);

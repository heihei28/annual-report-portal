insert into public.research_publications
  (department_id, title, authors, venue, pub_type, indexing, published_on)
select d.id,
  'A study of ' || (array['adaptive learning','energy efficiency','signal denoising',
                          'predictive maintenance','secure protocols','edge analytics'])[1 + (g % 6)]
    || ' (' || d.code || ' ' || g || ')',
  (select p.full_name from public.profiles p
    where p.department_id = d.id and p.role = 'faculty' order by random() limit 1),
  (array['IEEE Access','Elsevier Procedia','Springer LNCS',
         'Journal of Engineering Research','ACM Digital Library'])[1 + (g % 5)],
  case when g % 2 = 0 then 'journal' else 'conference' end,
  (array['Scopus','Web of Science','UGC-CARE'])[1 + (g % 3)],
  date '2026-06-15' + (g * 9)
from public.departments d, generate_series(1, 8) g;

insert into public.events (department_id, name, event_type, held_on, participants, description)
select d.id,
  (array['Guest lecture on industry trends','Hands-on workshop','Technical symposium',
         'Alumni interaction','Coding contest','Industrial visit'])[g] || ' - ' || d.code,
  (array['lecture','workshop','symposium','alumni','contest','visit'])[g],
  date '2026-07-01' + (g * 11),
  40 + g * 15,
  'Organised by the department for students of all years.'
from public.departments d, generate_series(1, 6) g;

insert into public.achievements (department_id, student_id, category, title, level, achieved_on)
select d.id,
  (select s.id from public.students s where s.department_id = d.id order by random() limit 1),
  (array['Hackathon','Sports','Paper presentation','Certification','Internship'])[1 + (g % 5)],
  (array['Winner','Runner-up','Finalist','Merit award','Best project'])[1 + ((g + 2) % 5)]
    || ' in ' ||
  (array['a hackathon','an inter-college sports meet','a paper presentation contest',
         'a certification programme','an internship challenge'])[1 + (g % 5)],
  (array['college','state','national'])[1 + (g % 3)],
  date '2026-07-05' + (g * 7)
from public.departments d, generate_series(1, 10) g;
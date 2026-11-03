alter table public.skills
  add column effort_hours int not null default 20
  check (effort_hours between 5 and 200);

update public.skills set effort_hours = case skill_group
  when 'Core Fundamentals'      then 30
  when 'Applied Technical'      then 35
  when 'Tools & Systems'        then 25
  when 'Problem Solving'        then 40
  when 'Communication'          then 20
  when 'Teamwork & Leadership'  then 20
  when 'Work Habits'            then 15
  else 20 end;
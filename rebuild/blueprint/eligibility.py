"""Conservative remaining-eligibility projection, not NCAA certification.

Current class + same-identity career observations + roster start season support a
projection. No automatic redshirt, COVID, JUCO or court-order bonus. The 2026
transition rule permits the more favorable old/new clock for eligible incumbents.
"""
from collections import Counter
from datetime import date
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
RULE_URL='https://www.ncaa.org/eligibility-center/division-i-and-division-ii-age-based-eligibility-rules/'
CLASS_YEAR={'fr':1,'freshman':1,'so':2,'sophomore':2,'jr':3,'junior':3,'sr':4,'senior':4}

def class_year(value):return CLASS_YEAR.get(str(value).lower().strip().replace('.',''))

def roster_index(rows):
 records=[(r['teamId'],p) for r in rows for p in r['players']];counts=Counter((t,p['id']) for t,p in records)
 return {(t,p['id']):p for t,p in records if counts[t,p['id']]==1}

def project(player,history,season,roster=None,override=None):
 target=season+1;flags=['Projection only; academic and transfer requirements still apply.'];source=f'https://barttorvik.com/playerstat.php?year={season}'
 result={'status':'uncertain','target_season':target,'remaining_after_current':None,'basis':'Insufficient career evidence','flags':flags,'rule_url':RULE_URL,'source_url':source}
 if override and override.get('target_season')==target and override.get('name')==player['name']:
  if not override.get('source_url') or not override.get('checked_on'):raise ValueError('Eligibility override needs cited dated evidence')
  result.update(override);return result
 cy=class_year(player.get('class'))
 if not cy:
  result['basis']='Class is missing or requires an individual graduate/redshirt review';return result
 # Observed Division I seasons are not proof of the first full-time enrollment.
 observed=sorted(y for y,p in history.items() if y<=season and p['id']==player['id'] and p['name']==player['name'])
 first=min(observed+[season-cy+1])
 if roster:
  start=roster.get('startSeason')
  if isinstance(start,(int,float)) and 1900<start<=season:first=min(first,int(start))
  result['source_url']=f'https://api.collegebasketballdata.com/teams/roster?season={season}'
 flags.append('First enrollment inferred from class and observed career; non-DI history may be incomplete.')
 result['first_observed_season']=first
 # Five-year clock under the old route. Do not presume unrecorded extensions.
 clock_remaining=first+4-season
 old_remaining=min(4-cy,clock_remaining)
 new_start=first
 dob=roster.get('dateOfBirth') if roster else None
 if dob:
  birth=date.fromisoformat(dob[:10]);age_start=birth.year+20+int((birth.month,birth.day)>=(9,1));new_start=min(new_start,age_start)
 else:flags.append('Age cutoff unverified; no birth date supplied by roster source.')
 new_remaining=new_start+4-season
 # For four-season seniors, require evidence they were still in their first
 # three playing years in 2025–26. Avoid extending already-exhausted careers.
 prior=history.get(season-1);prior_class=class_year(prior.get('class')) if prior else None
 transition_supported=cy<4 or (prior_class is not None and prior_class<=3)
 if not transition_supported and old_remaining<=0:
  result['basis']='Senior transition eligibility needs review; prior-year remaining eligibility not established';return result
 remaining=max(old_remaining,new_remaining if transition_supported else 0)
 if remaining>0:
  result.update(status='projected_remaining',remaining_after_current=int(remaining),basis='Class/career history projects time in the eligibility window')
  if old_remaining<=0:result['basis']='Projected additional season under the 2026 age-based transition';flags.append('Senior inclusion depends on the age-based transition; verify with school.')
 else:
  result.update(status='projected_exhausted',remaining_after_current=0,basis='Observed career reaches the standard eligibility window this season')
  flags.append('No unverified waiver or court extension is assumed.')
 return result

def apply(players,seasons,current_matches,season):
 folder=ROOT/f'data/cbbd/rosters/{season}';rosters=roster_index(json.loads((folder/'rosters.json').read_text()))
 override_path=ROOT/'eligibility-overrides.json';overrides=json.loads(override_path.read_text()) if override_path.exists() else {}
 history={}
 for y,rows in seasons.items():
  if y<=season:
   for p in rows:history.setdefault(p['id'],{})[y]=p
 for p in players:
  c=current_matches.get(p['id']);roster=rosters.get((c['teamId'],c['athleteId'])) if c else None
  p['eligibility_detail']=project(p,history.get(p['id'],{}),season,roster,overrides.get(p['id']))
  d=p['eligibility_detail'];p['eligibility']=f"Projected remaining: {d['remaining_after_current']} season(s)" if d['status']=='projected_remaining' else d['status'].replace('_',' ').capitalize()
 return {'target_season':season+1,'policy':'Projected remaining eligibility only; exceptions flagged; uncertain/exhausted excluded.',
         'counts':dict(Counter(p['eligibility_detail']['status'] for p in players)),
         'roster_source':json.loads((folder/'meta.json').read_text()),'rule_url':RULE_URL}


def audit_index(players,matches):
 """Carry the board's exact projections across verified CBBD identities."""
 records={};counts=Counter(str(c['athleteId']) for c in matches.values())
 for p in players:
  c=matches.get(p['id'])
  if c and counts[str(c['athleteId'])]==1:
   records[str(c['athleteId'])]={'name':c['name'],'team_id':c['teamId'],
                               'class':p['class'],'eligibility_detail':p['eligibility_detail']}
 return records

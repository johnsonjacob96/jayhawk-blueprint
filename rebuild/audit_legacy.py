#!/usr/bin/env python3
"""Evaluate the frozen May Blueprint against observed 2026–27 results. No refit."""
import argparse,collections,hashlib,json,math,random,re
from pathlib import Path
from statistics import mean,median
from blueprint import independent as I
ROOT=Path(__file__).resolve().parent
SCORES={'fit':'Original displayed grade','embedded_fit':'Embedded saved grade','quality':'Original quality component','ku_fit':'Original KU fit component','translation':'Original translation component','bpm':'Saved prior BPM','prior_porpag':'Prior CBBD PORPAG (retrospective baseline)'}
# Explicit school aliases, supported by the CBBD team directory. No fuzzy players.
TEAM_ALIASES={'Virginia Commonwealth Rams':'VCU','Santa Clara University Broncos':'Santa Clara','Loyola Marymount Lions':'Loyola Marymount','Miami (FL) Hurricanes':'Miami','University of Texas Arlington Mavericks':'UT Arlington'}
def ranks(values):
 order=sorted(range(len(values)),key=lambda i:values[i]);out=[0.]*len(values);i=0
 while i<len(order):
  j=i+1
  while j<len(order) and values[order[j]]==values[order[i]]:j+=1
  for k in range(i,j):out[order[k]]=(i+j-1)/2
  i=j
 return out

def correlation(x,y):
 if len(x)<3:return None
 a=ranks(x);b=ranks(y);ma=mean(a);mb=mean(b)
 den=math.sqrt(sum((v-ma)**2 for v in a)*sum((v-mb)**2 for v in b))
 return sum((u-ma)*(v-mb) for u,v in zip(a,b))/den if den else None

def join_origins(players,season,directory):
 matches,mapping=I.crosswalk(players,season);aliases=collections.defaultdict(set)
 for t in directory:
  for name in [t.get('displayName'),t['school']+' '+(t.get('mascot') or ''),t['school']]:
   if name:aliases[I.name_key(name)].add(t['id'])
 by=collections.defaultdict(list)
 for p in season['players']:by[(I.name_key(p['name']),p['teamId'])].append(p)
 for p in players:
  ids=aliases[I.name_key(TEAM_ALIASES.get(p['team'],p['team']))]
  if len(ids)==1:
   rows=by[(I.name_key(p['name']),next(iter(ids)))]
   if len(rows)==1:matches[p['id']]=rows[0]
 counts=collections.Counter(p['athleteId'] for p in matches.values())
 return {k:p for k,p in matches.items() if counts[p['athleteId']]==1}

def summarize(rows):
 metrics={}
 for key,label in SCORES.items():
  subset=[p for p in rows if p.get(key) is not None];n=len(subset)
  if not n:continue
  # Include ties at the top-quintile boundary instead of arbitrarily cutting names.
  top_cut=sorted(p[key] for p in subset)[max(0,n-math.ceil(n*.2))]
  outcome_cut=sorted(p['actual'] for p in subset)[max(0,n-math.ceil(n*.2))]
  top=[p for p in subset if p[key]>=top_cut]
  metrics[key]={'label':label,'n':n,'spearman':rounded(correlation([p[key] for p in subset],[p['actual'] for p in subset])),
                'top_n':len(top),'score_cutoff':top_cut,'top_mean_porpag':rounded(mean(p['actual'] for p in top)),
                'pool_mean_porpag':rounded(mean(p['actual'] for p in subset)),
                'top_quintile_precision':rounded(mean(p['actual']>=outcome_cut for p in top)),
                'actual_top_cutoff':outcome_cut,'outcome_top_rate':rounded(mean(p['actual']>=outcome_cut for p in subset))}
 bands=[]
 for lo,hi in [(40,49),(50,59),(60,69),(70,79),(80,89),(90,99)]:
  group=[p for p in rows if lo<=p['fit']<=hi]
  if group:bands.append({'band':f'{lo}–{hi}','n':len(group),'mean_porpag':rounded(mean(p['actual'] for p in group)),'median_porpag':rounded(median(p['actual'] for p in group)),'mean_minutes_share':rounded(mean(p['minutes_share'] for p in group))})
 return {'n':len(rows),'metrics':metrics,'bands':bands}

def rounded(x):return round(x,4) if x is not None else None

def paired_bootstrap(rows,baseline='bpm',repetitions=1000):
 rows=[r for r in rows if r.get(baseline) is not None]
 if len(rows)<10:return {'n':len(rows),'difference':None,'interval':None}
 x=[r['fit'] for r in rows];b=[r[baseline] for r in rows];y=[r['actual'] for r in rows];rng=random.Random(20261207);draws=[]
 for _ in range(repetitions):
  idx=[rng.randrange(len(rows)) for _ in rows]
  a=correlation([x[i] for i in idx],[y[i] for i in idx]);c=correlation([b[i] for i in idx],[y[i] for i in idx])
  if a is not None and c is not None:draws.append(a-c)
 draws.sort()
 return {'n':len(rows),'baseline':baseline,'model_spearman':rounded(correlation(x,y)),'baseline_spearman':rounded(correlation(b,y)),'difference':rounded(correlation(x,y)-correlation(b,y)),
         'interval':[rounded(draws[int(.025*len(draws))]),rounded(draws[int(.975*len(draws))])],
         'bootstrap_repetitions':len(draws),'interval_note':'Exploratory player-resampled 95% interval; does not account for shared teams or later season changes.'}

def current_eligibility(player,index,target_season):
 row=index.get(str(player['athleteId']))
 if (row and row['team_id']==player['teamId'] and I.name_key(row['name'])==I.name_key(player['name'])
     and row['eligibility_detail']['target_season']==target_season):
  return {'current_class':row['class'],'eligibility_detail':row['eligibility_detail']}
 return {'current_class':None,'eligibility_detail':{'status':'uncertain','target_season':target_season,
         'remaining_after_current':None,'basis':'No unique current name-and-team eligibility match',
         'flags':['Remaining eligibility needs individual verification.']}}

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--as-of',required=True);a=ap.parse_args()
 frozen=json.loads((ROOT/'legacy-frozen.json').read_text());origin=I.load(2026);current=I.load(2027)
 directory=json.loads((ROOT/'data/legacy-audit/teams.json').read_text());matches=join_origins(frozen['players'],origin,directory)
 eligibility=json.loads((ROOT/'data/eligibility/current.json').read_text())
 expected_players=json.loads((ROOT/'data/cbbd/national/2027/players.meta.json').read_text())['sha256']
 expected_rosters=json.loads((ROOT/'data/cbbd/rosters/2027/meta.json').read_text())['sha256']
 if (eligibility['season']!=2027 or eligibility['as_of']!=a.as_of
     or eligibility['players_sha256']!=expected_players or eligibility['rosters_sha256']!=expected_rosters):
  raise ValueError('Eligibility snapshot is stale; rebuild the current board before its audit')
 future=I.unique_players(current);rows=[];missing=[]
 for p in frozen['players']:
  o=matches.get(p['id']);q=future.get(o['athleteId']) if o else None
  if not o:reason='No unique verified 2025–26 Division I identity (includes non-DI players and recruits)'
  elif not q or I.name_key(q['name'])!=I.name_key(o['name']):reason='No unique observed 2026–27 Division I result'
  elif not q['games'] or q['m']['porpag'] is None:reason='No played-game production outcome'
  else:reason=None
  if reason:missing.append({'name':p['name'],'team':p['team'],'grade':p['fit'],'reason':reason});continue
  conference=origin['ratings'].get(q['teamId']);gap=origin['conferences'][conference['conference']]-origin['conferences'][o['league']] if conference else None
  rows.append({**p,**current_eligibility(q,eligibility['players'],2028),'athlete_id':o['athleteId'],'prior_team':o['team'],'current_team':q['team'],'actual':q['m']['porpag'],
               'prior_porpag':o['m']['porpag'],'transfer':o['teamId']!=q['teamId'],'step_up':o['teamId']!=q['teamId'] and gap is not None and gap>=5,
               'competition_gap':rounded(gap),'games':q['games'],'minutes':q['minutes'],'minutes_share':q['m']['minute_share'],
               'ppg':rounded(q['points']/q['games']),'points100':rounded(q['m']['points100']),
               'true_shooting':rounded(q['m']['ts']),'win_shares_per40':q.get('winShares',{}).get('totalPer40')})
 raw_legacy=(ROOT.parent/'legacy/index.html').read_bytes()
 if hashlib.sha256(raw_legacy).hexdigest()!=frozen['source_sha256']:raise ValueError('Frozen model no longer matches original source')
 original=json.loads(re.search(r'var PLAYERS = (\[.*\]);',raw_legacy.decode())[1])
 input_checks={'implausible_minutes':sum(bool(p.get('mp') and p.get('bpm_g') and p['mp']>60*p['bpm_g']) for p in original),'turnover_values_0_to_1':sum(p.get('tov_pct') is not None and 0<=p['tov_pct']<=1 for p in original),'scores_changed_on_initialization':sum(p['fit']!=p['embedded_fit'] for p in frozen['players'])}
 groups={'all_observed':rows,'actual_transfers':[r for r in rows if r['transfer']],
         'moving_up':[r for r in rows if r['step_up']], 'original_portal_flags':[r for r in rows if r['portal']],
         'available_portal':[r for r in rows if r['available_portal']],
         'kansas_arrivals':[r for r in rows if r['transfer'] and r['current_team']=='Kansas'],
         'at_least_100_minutes':[r for r in rows if r['minutes']>=100 and r['games']>=5]}
 report={'as_of':a.as_of,'input_season':2026,'outcome_season':2027,'frozen_model':{k:v for k,v in frozen.items() if k!='players'},
         'original_pool':[{k:p[k] for k in ['id','fit','embedded_fit','portal','available_portal']} for p in frozen['players']],
         'eligibility':{'target_season':2028,'counts':dict(collections.Counter(p['eligibility_detail']['status'] for p in rows)),'default_filter':'projected_remaining','source_as_of':eligibility['as_of']},
         'input_checks':input_checks,'coverage':{'original_players':len(frozen['players']),'origin_matches':len(matches),'observed_outcomes':len(rows),
                     'missing_reasons':dict(collections.Counter(p['reason'] for p in missing)),
                     'manual_overrides_observed':sum(r['manual'] for r in rows),'median_games':median(r['games'] for r in rows)},
         'groups':{k:summarize(v) for k,v in groups.items()},
         'paired_baseline_checks':{k:paired_bootstrap(groups[k]) for k in ['all_observed','actual_transfers','moving_up']},
         'secondary_outcomes':{k:{s:rounded(correlation([r[s] for r in rows if r.get(s) is not None and r.get(k) is not None],[r[k] for r in rows if r.get(s) is not None and r.get(k) is not None])) for s in ['fit','bpm','quality','ku_fit']} for k in ['minutes_share','ppg','points100','true_shooting','win_shares_per40']},
         'source_files':{f'{y}/{kind}':json.loads((ROOT/f'data/cbbd/national/{y}/{kind}.meta.json').read_text()) for y in [2026,2027] for kind in ['players','teams','ratings']},
         'players':sorted(rows,key=lambda p:(-p['fit'],p['name'])),'unmatched':missing,
         'limits':['Early-season national ranking audit, not proof of Kansas-specific fit or final-season accuracy.',
                   'No grades or model weights refit using current outcomes. Original roster needs and named overrides remain unchanged.',
                   'PORPAG is an offensive production proxy, not overall defensive value or team wins.',
                   'A 0–99 scouting grade was not a forecast in PORPAG units; no misleading grade-minus-PORPAG error or probability accuracy is computed.',
                   'Unmatched, non-DI and unobserved players remain unknown, never zeroes. Primary observed-outcome analysis has no destination minutes floor.',
                   'Current source aggregates can include corrections since games were played. Identity and coverage exclusions can bias observed results.',
                   'Eligibility filters the visible list by default; historical ranking accuracy and saved ranks retain the full selected cohort.',
                   'Prior CBBD PORPAG baseline is reconstructed from a later archived source; saved BPM is the actual original-input baseline.']}
 out=ROOT/'data/legacy-audit/report.json';out.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
 public={**report,'players':[{k:r.get(k) for k in ['id','available_portal','current_class','eligibility_detail','name','prior_team','current_team','fit','embedded_fit','bpm','quality','ku_fit','translation','actual','games','minutes','ppg','transfer','step_up','manual','portal','true_shooting','minutes_share','win_shares_per40']} for r in report['players']]}
 (ROOT/'web/audit-data.js').write_text('window.BLUEPRINT_AUDIT='+json.dumps(public,separators=(',',':'),allow_nan=False).replace('</','<\\/')+';\n')
 print(json.dumps({'coverage':report['coverage'],'groups':{k:v['metrics'].get('fit') for k,v in report['groups'].items()},'baseline':report['paired_baseline_checks']},indent=2))
if __name__=='__main__':main()

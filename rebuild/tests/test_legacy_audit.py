import unittest
from audit_legacy import ranks,correlation,summarize,join_origins,current_eligibility
from blueprint.eligibility import project,audit_index
class AuditTests(unittest.TestCase):
 def test_ranks_preserve_ties(self):
  self.assertEqual(ranks([5,1,5,9]),[1.5,0,1.5,3]);self.assertEqual(correlation([1,2,3],[3,2,1]),-1)
  self.assertIsNone(correlation([1,1,1],[1,2,3]))
 def test_top_group_does_not_arbitrarily_split_score_ties(self):
  rows=[{'fit':v,'actual':v,'minutes_share':20} for v in [40,40,60,80,80]]
  report=summarize(rows);self.assertEqual(report['metrics']['fit']['top_n'],2)
 def test_origin_identity_requires_team(self):
  players=[{'id':'one','name':'Same Name','team':'Kansas Jayhawks'}]
  season={'players':[{'name':'Same Name','teamId':2,'athleteId':5}],'ratings':{1:{'team':'Kansas'},2:{'team':'Duke'}}}
  directory=[{'id':1,'school':'Kansas','mascot':'Jayhawks','displayName':'Kansas Jayhawks'}]
  self.assertEqual(join_origins(players,season,directory),{})
class AuditEligibilityTests(unittest.TestCase):
 def test_reuses_projection_only_for_same_player_team_and_target(self):
  detail={'status':'projected_remaining','target_season':2028,'remaining_after_current':1,'flags':[]}
  p={'id':'torvik1','class':'Jr','eligibility_detail':detail}
  c={'athleteId':10,'teamId':7,'name':'One Player'}
  index=audit_index([p],{'torvik1':c})
  self.assertEqual(current_eligibility(c,index,2028)['eligibility_detail'],detail)
  for wrong in [{**c,'teamId':8},{**c,'name':'Another Player'},{**c,'athleteId':11}]:
   self.assertEqual(current_eligibility(wrong,index,2028)['eligibility_detail']['status'],'uncertain')
  self.assertEqual(current_eligibility(c,index,2029)['eligibility_detail']['status'],'uncertain')
 def test_ambiguous_id_does_not_inherit_eligibility(self):
  p={'id':'one','class':'Jr','eligibility_detail':{'status':'projected_remaining'}}
  c={'athleteId':10,'teamId':7,'name':'One Player'}
  self.assertEqual(audit_index([p],{'one':c,'two':c}),{})
class EligibilityTests(unittest.TestCase):
 def player(self,year='Jr'):return {'id':'1','name':'One','class':year}
 def test_underclass_projection(self):
  p=self.player();r=project(p,{2025:self.player('Fr'),2026:self.player('So'),2027:p},2027)
  self.assertEqual(r['status'],'projected_remaining');self.assertGreaterEqual(r['remaining_after_current'],1)
 def test_senior_transition_can_have_another_year(self):
  p=self.player('Sr');r=project(p,{2024:self.player('Fr'),2026:self.player('Jr'),2027:p},2027)
  self.assertEqual(r['status'],'projected_remaining');self.assertEqual(r['remaining_after_current'],1)
  self.assertIn('transition',r['basis'])
 def test_old_clock_is_not_reset_by_transfer_or_class_label(self):
  p=self.player();r=project(p,{2022:self.player('Fr'),2027:p},2027)
  self.assertEqual(r['status'],'projected_exhausted')
 def test_unknown_senior_not_automatically_extended(self):
  p=self.player('Sr');self.assertEqual(project(p,{2027:p},2027)['status'],'uncertain')
 def test_age_trigger_and_roster_end_season(self):
  p=self.player('Sr');h={2024:self.player('Fr'),2026:self.player('Jr'),2027:p}
  r=project(p,h,2027,{'dateOfBirth':'2002-01-01','startSeason':2024,'endSeason':2027})
  self.assertEqual(r['status'],'projected_exhausted')
  r=project(p,h,2027,{'dateOfBirth':'2004-01-01','startSeason':2024,'endSeason':2027})
  self.assertEqual(r['status'],'projected_remaining') # endSeason is last observed roster season, not an eligibility endpoint.
 def test_unknown_class_and_future_override(self):
  p=self.player('Gr');self.assertEqual(project(p,{},2027)['status'],'uncertain')
  self.assertEqual(project(p,{},2027,override={'target_season':2029,'status':'confirmed_remaining','name':'One'})['status'],'uncertain')
if __name__=='__main__':unittest.main()

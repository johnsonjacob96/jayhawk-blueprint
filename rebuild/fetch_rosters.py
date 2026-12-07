#!/usr/bin/env python3
"""Private roster metadata for projected eligibility; endSeason is NOT eligibility."""
import argparse,hashlib,json
from datetime import datetime,timezone
from pathlib import Path
from urllib.request import Request,urlopen
from fetch_cbbd import api_key
ROOT=Path(__file__).resolve().parent

def fetch(season):
 url=f'https://api.collegebasketballdata.com/teams/roster?season={season}'
 with urlopen(Request(url,headers={'Authorization':'Bearer '+api_key()}),timeout=60) as response:raw=response.read()
 rows=json.loads(raw)
 if not isinstance(rows,list) or len(rows)<300 or any(r['season']!=season for r in rows):raise ValueError('Incomplete/wrong-season roster data')
 folder=ROOT/f'data/cbbd/rosters/{season}';folder.mkdir(parents=True,exist_ok=True)
 meta={'season':season,'url':url,'fetched_at':datetime.now(timezone.utc).isoformat(),'sha256':hashlib.sha256(raw).hexdigest(),'teams':len(rows)}
 archive=folder/'snapshots'/meta['sha256'];archive.mkdir(parents=True,exist_ok=True)
 (archive/'rosters.json').write_bytes(raw);(archive/'meta.json').write_text(json.dumps(meta))
 (folder/'rosters.json').write_bytes(raw);(folder/'meta.json').write_text(json.dumps(meta))
 directory=ROOT/'data/legacy-audit/teams.json'
 if not directory.exists():
  with urlopen(Request('https://api.collegebasketballdata.com/teams?season=2026',headers={'Authorization':'Bearer '+api_key()}),timeout=60) as response:team_raw=response.read()
  teams=json.loads(team_raw)
  if not isinstance(teams,list) or len(teams)<300:raise ValueError('Incomplete origin team directory')
  directory.parent.mkdir(parents=True,exist_ok=True);directory.write_bytes(team_raw)
 print(json.dumps(meta))
if __name__=='__main__':
 ap=argparse.ArgumentParser();ap.add_argument('--season',type=int,default=2027);fetch(ap.parse_args().season)

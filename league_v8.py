"""Local-only League observer and event classifier. No Riot account credentials."""
import logging,time,requests,urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
BASE='https://127.0.0.1:2999/liveclientdata/'
log=logging.getLogger('GEEK PAL')

def norm(s):
 # League events use the game name, while activeplayername may use RiotID#TAG.
 return str(s or '').strip().casefold()

def game_name(s):
 return norm(s).split('#', 1)[0].strip()


class LeagueV8:
 def __init__(self):
  self.session=requests.Session();self.connected=False;self.seen=set();self.player='';self.team='';self.teams={};self.last_clock=None;self.last_multikill=0;self.last_multikill_time=-1;self.pending=[];self.pending_since=0;self.match_index=0
 def get(self,path):
  r=self.session.get(BASE+path,verify=False,timeout=1.1);r.raise_for_status();return r.json()
 def reset(self):
  self.seen=set();self.last_multikill=0;self.last_multikill_time=-1;self.pending=[];self.pending_since=0;self.match_index+=1;self._initialised=False;self.team='';self.teams={}
 def disconnect(self):
  self.connected=False;self.last_clock=None;self.pending=[];self.pending_since=0
 def poll(self):
  """Returns list of (reaction_key, description). Batch nearby events for priority."""
  now=time.monotonic()
  try:
   payload=self.get('eventdata'); events=payload.get('Events',[])
   if not isinstance(events,list):return []
   self.connected=True
   try:
    name=self.get('activeplayername')
    if isinstance(name,str) and name.strip():self.player=name.strip()
   except (requests.RequestException,ValueError):pass
   try:
    players=self.get('playerlist')
    if isinstance(players,list):
     teams={}
     for p in players:
      if not isinstance(p,dict):continue
      team=p.get('team'); aliases=[p.get('summonerName'),p.get('riotId'),p.get('riotIdGameName')]
      for alias in aliases:
       if alias and team:
        teams[norm(alias)]=team
        teams[game_name(alias)]=team
     if teams:self.teams=teams
   except (requests.RequestException,ValueError):pass
   mykey=norm(self.player)
   self.team=self.teams.get(mykey,self.teams.get(game_name(self.player),self.team))
   # Detect match reset via game clock regression or EventID regression.
   maxid=max((e.get('EventID',-1) for e in events if isinstance(e,dict) and isinstance(e.get('EventID'),int)),default=-1)
   latest=max((float(e.get('EventTime',0)) for e in events if isinstance(e,dict)),default=0)
   if self.last_clock is not None and latest+20<self.last_clock:self.reset()
   elif self.seen and maxid>=0 and maxid<max(self.seen):self.reset()
   self.last_clock=latest
   # On first connection, baseline existing history; no old-event replay.
   if not self.seen and not self.pending and maxid>=0 and not getattr(self,'_initialised',False):
    self.seen={e['EventID'] for e in events if isinstance(e,dict) and isinstance(e.get('EventID'),int)}
    self._initialised=True
    log.info('League connected: player=%s team=%s; baselined %s existing events',self.player or '?',self.team or '?',len(self.seen))
    return []
   new=[]
   for e in events:
    if not isinstance(e,dict):continue
    eid=e.get('EventID')
    if not isinstance(eid,int) or eid in self.seen:continue
    self.seen.add(eid);new.append(e)
   if new:
    if not self.pending:self.pending_since=now
    self.pending.extend(new)
   if self.pending and now-self.pending_since>=0.65:
    batch=self.pending;self.pending=[];self.pending_since=0
    classified=self.classify(batch)
    if classified:log.info('League v8: %s', ' | '.join(f'{k} ({d})' for k,d in classified))
    return classified
   return []
  except (requests.RequestException,ValueError,TypeError) as exc:
   if self.connected:log.info('League API disconnected: %s',type(exc).__name__)
   self.disconnect();self._initialised=False;self.seen.clear();return []
 def classify(self,events):
  results=[]; me=game_name(self.player);team=self.team
  def relation(name):
   if not name:return 'unknown'
   if game_name(name)==me and me:return 'me'
   t=self.teams.get(norm(name),self.teams.get(game_name(name)))
   if not team or not t:return 'unknown'
   return 'ally' if t==team else 'enemy'
  for e in events:
   kind=e.get('EventName','');killer=e.get('KillerName','');victim=e.get('VictimName','');assists=e.get('Assisters',[]) or []
   myassist=bool(me and isinstance(assists,list) and any(game_name(a)==me for a in assists))
   kr=relation(killer);vr=relation(victim)
   label=f'{kind} #{e.get("EventID")}'
   if kind in ('ChampionKill','Multikill'):
    log.info('League attribution: event=%s killer=%r (%s) victim=%r (%s) me=%r team=%s',label,killer,kr,victim,vr,self.player,team)
   if kind=='ChampionKill':
    if vr=='me':results.append(('lol_death',label))
    elif kr=='me':results.append(('lol_kill',label))
    elif myassist:results.append(('lol_assist',label))
    elif kr=='ally' and vr=='enemy':results.append(('lol_team_kill',label))
    elif kr=='enemy' and vr=='ally':results.append(('lol_ally_death',label))
   elif kind=='FirstBlood':
    r=relation(e.get('Recipient'))
    if r=='me':results.append(('lol_firstblood',label))
    elif r=='ally':results.append(('lol_team_firstblood',label))
    elif r=='enemy':results.append(('lol_enemy_firstblood',label))
   elif kind=='Multikill':
    count=e.get('KillStreak',0)
    if kr=='me' and isinstance(count,int) and count>=2:
     # repeated count 6 should not repeat, but new sequences can reset to 2
     et=float(e.get('EventTime',0))
     if count<self.last_multikill or et-self.last_multikill_time>20:self.last_multikill=0
     if count>self.last_multikill:
      self.last_multikill=count;self.last_multikill_time=et
      results.append((f'lol_multi{min(count,6)}',label))
   elif kind=='Ace':
    t=e.get('AcingTeam')
    if team and t:results.append(('lol_ace' if str(t).upper()==str(team).upper() else 'lol_aced',label))
   elif kind=='DragonKill':
    dragon=str(e.get('DragonType','')).strip().lower();elder=dragon in ('elder','elderdragon','elder_dragon')
    # Only infer team from known killer team, not merely player participation
    if kr in ('me','ally'):
     results.append(('lol_elder' if elder else 'lol_dragon',f'{label} {dragon} ({kr})'))
    elif kr=='enemy':results.append(('lol_enemy_elder' if elder else 'lol_enemy_dragon',f'{label} {dragon}'))
   elif kind in ('BaronKill','HeraldKill','HordeKill'):
    base={'BaronKill':'baron','HeraldKill':'herald','HordeKill':'horde'}[kind]
    if kr in ('me','ally'):results.append(('lol_'+base,label))
    elif kr=='enemy':results.append(('lol_enemy_objective',label))
   elif kind in ('TurretKilled','InhibKilled'):
    key='TurretKilled' if kind=='TurretKilled' else 'InhibKilled'
    ident=str(e.get(key,''));target=None
    if '_TOrder_' in ident:target='ORDER'
    elif '_TChaos_' in ident:target='CHAOS'
    if team and target:
     lost=team==target
     results.append((('lol_tower_lost' if lost else 'lol_tower') if kind=='TurretKilled' else ('lol_inhib_lost' if lost else 'lol_inhib'),label))
   elif kind=='FirstBrick':
    if kr=='me' or kr=='ally':results.append(('lol_first_tower',label))
    elif kr=='enemy':results.append(('lol_first_tower_lost',label))
   elif kind=='GameEnd':
    result=e.get('Result','')
    if result=='Win':results.append(('lol_victory',label))
    elif result=='Lose':results.append(('lol_defeat',label))
   elif kind=='MinionsSpawning':results.append(('lol_minions',label))
  # Suppress generic kill when more specific kill/multikill is in same batch;
  # similarly FirstBrick vs turret, Ace vs pentakill.
  keys={r[0] for r in results}
  if any(k.startswith('lol_multi') for k in keys) or 'lol_firstblood' in keys:results=[r for r in results if r[0]!='lol_kill']
  if 'lol_first_tower' in keys:results=[r for r in results if r[0]!='lol_tower']
  if 'lol_first_tower_lost' in keys:results=[r for r in results if r[0]!='lol_tower_lost']
  priorities=['lol_victory','lol_defeat','lol_multi6','lol_multi5','lol_multi4','lol_multi3','lol_multi2','lol_death','lol_firstblood','lol_aced','lol_ace','lol_elder','lol_enemy_elder','lol_first_tower_lost','lol_first_tower','lol_tower_lost','lol_inhib_lost','lol_baron','lol_dragon','lol_enemy_dragon','lol_enemy_objective','lol_tower','lol_inhib','lol_herald','lol_horde','lol_ally_death','lol_team_kill','lol_kill','lol_assist','lol_team_firstblood','lol_enemy_firstblood','lol_minions']
  results.sort(key=lambda x: priorities.index(x[0]) if x[0] in priorities else 999)
  return results[:1]

"""GEEK PAL v7. Local only: GeekMagic LAN + optional League loopback + LHM loopback."""
import ctypes,json,logging,random,sys,time
from ctypes import wintypes
from pathlib import Path
from logging.handlers import RotatingFileHandler
import requests
from geekmagic_device import validate_ip,device_profile,local_device_request
from pc_awareness import foreground_process,detect_game,music_active
from hardware_v7 import sample,exceeded
from league_v8 import LeagueV8
ROOT=Path(__file__).resolve().parent
log=logging.getLogger('GEEK PAL')
def idle_seconds():
    if sys.platform!='win32':return 0
    class LASTINPUTINFO(ctypes.Structure):
        _fields_=[('cbSize',wintypes.UINT),('dwTime',wintypes.DWORD)]
    info=LASTINPUTINFO();info.cbSize=ctypes.sizeof(info)
    if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):return 0
    return ((ctypes.windll.kernel32.GetTickCount()-info.dwTime)&0xffffffff)/1000
class Cube:
    def __init__(self,cfg):
        self.base=validate_ip(cfg)
        p=ROOT/'confirmed_uploads.json'
        if not p.exists():raise RuntimeError('Copy confirmed_uploads.json from your WORKING v6 folder.')
        self.paths=json.loads(p.read_text(encoding='utf-8'))
        # Only use the nine files confirmed on this device; no stale deleted GIFs.
        allowed=set(json.loads((ROOT/'CURRENT_DEVICE_GIFS.json').read_text(encoding='utf-8')).values())
        self.paths={k:v for k,v in self.paths.items() if v in allowed}
        self.paths.update(json.loads((ROOT/'CURRENT_DEVICE_GIFS.json').read_text(encoding='utf-8')))
        for key,default in {'curious':'think','clock':'idle','talk':'happy','music':'happy','game_apex':'game','game_enter':'game'}.items():
            self.paths.setdefault(key,self.paths[default])
        extra=ROOT/'v8_uploaded_gifs.json'
        if extra.exists():
            custom=json.loads(extra.read_text(encoding='utf-8'))
            # Ignore deleted v8.2/v8.3 GIF mappings after the replacement cleanup.
            custom={k:v for k,v in custom.items() if isinstance(v,str) and v.startswith('/image/') and v.lower().endswith('.gif') and '..' not in v}
            self.paths.update(custom)
        if not self.paths.get('idle'):raise RuntimeError('Missing idle GIF mapping.')
        self.selected=None
        with requests.Session() as s:device_profile(s,self.base)
        log.info('Using %s existing GIF paths. No uploads.',len(self.paths))
    def select(self,mood):
        if mood not in self.paths:
            fallback={'lol_death':'think','lol_aced':'think','lol_defeat':'think','lol_ally_death':'think','lol_tower_lost':'alert','lol_inhib_lost':'alert','lol_first_tower_lost':'alert','lol_enemy_dragon':'think','lol_enemy_elder':'alert','lol_enemy_objective':'think','lol_multi2':'celebrate','lol_multi3':'celebrate','lol_multi4':'celebrate','lol_multi5':'celebrate','lol_multi6':'celebrate','lol_victory':'celebrate','lol_kill':'celebrate','lol_assist':'happy','lol_firstblood':'celebrate','lol_dragon':'happy','lol_elder':'celebrate','lol_baron':'celebrate','lol_herald':'happy','lol_horde':'happy','lol_tower':'happy','lol_first_tower':'celebrate','lol_inhib':'happy','lol_ace':'celebrate','lol_team_kill':'happy','lol_team_firstblood':'happy','lol_enemy_firstblood':'think','lol_minions':'game'}
            mood=fallback.get(mood,'idle')
            if mood not in self.paths:mood='idle'
        if self.selected==mood:return
        local_device_request(self.base,'GET','/set',params={'theme':3},timeout=8)
        local_device_request(self.base,'GET','/set',params={'img':self.paths[mood]},timeout=8)
        self.selected=mood
        log.info('SHOW %s -> %s',mood.upper(),self.paths[mood])
def read_command():
    p=ROOT/'command.txt'
    if not p.exists():return None
    try:return p.read_text(encoding='utf-8').strip().lower()
    finally:p.unlink(missing_ok=True)
def main():
    cfg=json.loads((ROOT/'config.json').read_text(encoding='utf-8'))
    logging.basicConfig(level=logging.INFO,format='%(asctime)s | %(message)s',datefmt='%H:%M:%S',
                        handlers=[logging.StreamHandler(),RotatingFileHandler(ROOT/'geekpal_v8.log',
                         maxBytes=cfg.get('log_max_bytes',1000000),backupCount=cfg.get('log_backup_count',3),encoding='utf-8')])
    cube=Cube(cfg);lol=LeagueV8()
    ps=__import__('psutil');ps.cpu_percent(None)
    now=time.monotonic();last_poll=0;last_lol_poll=0;metrics={};game=None;music=False;process=''
    session_start=None;last_game=None;session_reported=0;energy=85.0;last_energy=now
    manual=None;manual_end=0;idle_hold_end=0;event_mood=None;event_end=0;last_event=0
    glance_end=0;glance_mood='curious'
    next_glance=now+random.uniform(cfg['glance_min_seconds'],cfg['glance_max_seconds'])
    warn_start=None;warn_active=False;last_warning=None
    cube.select('idle')
    log.info('v8 offline ready. CTRL+C to stop. Energy %.0f/100',energy)
    while True:
        now=time.monotonic()
        cmd=read_command()
        if cmd:
            if cmd in cube.paths:
                manual=cmd;manual_end=now+cfg.get('manual_seconds',6)
                idle_hold_end=manual_end+cfg.get('return_idle_seconds',15)
                log.info('Manual expression: %s',cmd)
            else:log.warning('Unknown expression: %s',cmd)
        if now>=last_poll:
            metrics=sample(cfg)
            process=foreground_process()
            game=detect_game(cfg,process)
            # League foreground detection: no fullscreen guessing required
            if process in ('league of legends.exe','leagueclientux.exe') and not game:game='generic'
            music=music_active(cfg) if not game else False
            dt=max(0,min((now-last_energy)/60,1))
            last_energy=now
            if game:energy=max(5,energy-cfg['energy_decay_per_gaming_minute']*dt)
            elif idle_seconds()>=cfg['sleep_after_seconds']:energy=min(100,energy+cfg['energy_recovery_per_idle_minute']*dt)
            else:energy=min(100,energy+cfg['energy_recovery_per_idle_minute']*0.4*dt)
            if game:
                if session_start is None or game!=last_game:
                    session_start=now;session_reported=0;log.info('Gaming session started: %s',game)
                mins=int((now-session_start)/60)
                interval=max(1,cfg['session_log_every_minutes'])
                if mins//interval>session_reported:
                    session_reported=mins//interval
                    log.info('Gaming session %s: %s minutes; energy %.0f',game,mins,energy)
            elif session_start is not None:
                log.info('Gaming session ended: %s minutes',int((now-session_start)/60))
                session_start=None;session_reported=0
            last_game=game
            log.info('CPU %s%% RAM %s%% GPU %s%% GPU %sC CPU %sC VRAM %s/%s GB Energy %.0f',
                metrics.get('cpu_usage','N/A'),metrics.get('ram_usage','N/A'),
                metrics.get('gpu_usage','N/A'),metrics.get('gpu_temp','N/A'),
                metrics.get('cpu_temp','N/A'),metrics.get('gpu_vram_used_gb','N/A'),
                metrics.get('gpu_vram_total_gb','N/A'),energy)
            warn=exceeded(metrics,cfg)
            if warn:
                if warn_start is None or warn!=last_warning:warn_start=now
            else:warn_start=None
            last_warning=warn
            warn_active=warn_start is not None and now-warn_start>=cfg['warning_sustain_seconds']
            last_poll=now+cfg['monitor_every_seconds']
        # Poll League independently of hardware monitoring (fast enough for timely reactions).
        # League API is localhost only and available only while a match is active.
        if cfg.get('lol_live_events_enabled',True) and now>=last_lol_poll:
            last_lol_poll=now+cfg.get('lol_poll_seconds',0.8)
            reactions=lol.poll()
            if reactions:
                mood,desc=reactions[0]
                duration=cfg.get('lol_special_seconds',8) if mood in ('lol_multi5','lol_multi6','lol_victory','lol_defeat') else cfg.get('game_event_reaction_seconds',5)
                # High-priority events may override current animations; no generic cooldown.
                event_mood=mood;event_end=now+duration
                log.info('League reaction: %s -> %s (%ss)',desc,mood,duration)
        idle=idle_seconds()
        if now>=next_glance:
            next_glance=now+random.uniform(cfg['glance_min_seconds'],cfg['glance_max_seconds'])
            if cfg['personality_enabled'] and not game and idle<cfg['sleep_after_seconds'] and not music:
                glance_end=now+cfg['glance_duration_seconds']
                glance_mood=random.choices(['curious','think','happy'],weights=[4,4,2] if energy<30 else [4,3,4])[0]
        # Manual > manual idle hold > sustained hardware warning > League event > game > sleep > music > personality > idle
        if manual and now<manual_end:target=manual
        elif now<idle_hold_end:target='idle'
        elif warn_active:target='alert'
        elif now<event_end and lol.connected:target=event_mood
        elif game:target='game_'+game if 'game_'+game in cube.paths else 'game'
        elif idle>=cfg['sleep_after_seconds']:target='sleep'
        elif music:target='music'
        elif now<glance_end:target=glance_mood
        else:target='idle'
        if now>=manual_end:manual=None
        try:cube.select(target)
        except Exception as exc:log.warning('Display switch failed; retrying: %s',exc)
        time.sleep(cfg['loop_seconds'])
if __name__=='__main__':
    try:main()
    except KeyboardInterrupt:print('GEEK PAL stopped')
    except Exception:
        logging.exception('GEEK PAL startup/runtime error')
        input('Press Enter to close...')

"""Lightweight Windows activity detection; never reads keystrokes or window contents."""
import ctypes, sys, time
from ctypes import wintypes
import psutil

DEFAULT_GAMES = {
    'sekiro.exe': 'shinobi', 'eldenring.exe': 'tarnished',
    'r5apex.exe': 'apex', 'bloodborne.exe': 'hunter',
}

def foreground_process():
    if sys.platform != 'win32': return None
    hwnd = ctypes.windll.user32.GetForegroundWindow()
    if not hwnd: return None
    pid = wintypes.DWORD()
    ctypes.windll.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    try: return psutil.Process(pid.value).name().lower()
    except (psutil.Error, OSError): return None

def fullscreen_foreground():
    if sys.platform != 'win32': return False
    user32 = ctypes.windll.user32
    hwnd = user32.GetForegroundWindow()
    if not hwnd: return False
    rect = wintypes.RECT()
    if not user32.GetWindowRect(hwnd, ctypes.byref(rect)): return False
    w = user32.GetSystemMetrics(0); h = user32.GetSystemMetrics(1)
    return (rect.right-rect.left >= w-8 and rect.bottom-rect.top >= h-8)

def detect_game(cfg, process=None):
    process = process if process is not None else foreground_process()
    if not process: return None
    custom = {k.lower():v for k,v in cfg.get('custom_games',{}).items()}
    if process in custom: return custom[process]
    if process in cfg.get('ignored_apps',[]): return None
    # Only treat an unknown fullscreen app as a game if enabled. False by default
    # to avoid misidentifying a fullscreen browser or video player.
    if cfg.get('detect_unknown_fullscreen_games',False) and fullscreen_foreground():
        return 'generic'
    return None

def music_active(cfg):
    if not cfg.get('music_detection',True): return False
    names = set(cfg.get('music_processes',['spotify.exe']))
    try: return any(p.info['name'] and p.info['name'].lower() in names for p in psutil.process_iter(['name']))
    except psutil.Error: return False


def temperatures(cfg):
    """Optional LibreHardwareMonitor web server JSON, localhost only."""
    if not cfg.get('temperature_monitoring',False): return {}
    import requests
    url = 'http://127.0.0.1:8085/data.json'
    try: data=requests.get(url,timeout=1).json()
    except (requests.RequestException, ValueError): return {}
    found={}
    def walk(node, ancestry=''):
        if isinstance(node,list):
            for x in node: walk(x,ancestry)
        elif isinstance(node,dict):
            name=str(node.get('Text',''))
            full=(ancestry+' '+name).lower()
            val=str(node.get('Value','')).replace('°C','').replace('°','').strip()
            if 'temperature' in ancestry.lower() and ('cpu package' in name.lower() or 'gpu core' in name.lower()):
                try: found['cpu' if 'cpu' in name.lower() else 'gpu']=float(val)
                except ValueError: pass
            walk(node.get('Children',[]),full)
    walk(data)
    return found

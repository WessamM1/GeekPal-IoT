"""Create/remove Windows Startup launcher for current user. No admin needed."""
import os,sys
from pathlib import Path
root=Path(__file__).resolve().parent
startup=Path(os.environ['APPDATA'])/'Microsoft/Windows/Start Menu/Programs/Startup'
target=startup/'GEEK_PAL_V8.cmd'
if len(sys.argv)>1 and sys.argv[1]=='remove':
    target.unlink(missing_ok=True);print('Startup entry removed.')
else:
    target.write_text('@echo off\ncd /d "'+str(root)+'"\nstart "" /min cmd /c "pythonw offline_v8.py"\n',encoding='utf-8')
    print('Installed Startup entry:',target)
    print('Python must be available on PATH when Windows signs in.')

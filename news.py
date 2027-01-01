"""The notes shown after an update. They come from NOTES.md, which is also the text of the release: what is new in this
version is at the top, and every older version has its own "New in 1.2:" part below it."""
import os, re, sys
from version import VERSION
HERE=os.path.dirname(os.path.abspath(__file__)); KEY=r'Software\Microsoft\Windows\CurrentVersion\Uninstall\DeviantMaster'
def number(v): return tuple(int(x) for x in re.findall(r'\d+',str(v))[:4])
def every():
    """-> every version with its lines, newest first"""
    try: t=open(os.path.join(HERE,'NOTES.md'),encoding='utf-8-sig').read()
    except OSError: return []
    p=re.split(r'^New in ([\d.]+):\s*$',t,flags=re.M); L=[(VERSION,p[0])]+list(zip(p[1::2],p[2::2]))
    return [dict(version=v,lines=[x[2:].strip() for x in b.splitlines() if x.startswith('- ')]) for v,b in L]
def since(seen):
    """Everything newer than the version they last saw the notes of. Only the newest when that is not known."""
    return [n for n in every() if n['lines'] and (number(seen)<number(n['version']) if number(seen) else n['version']==VERSION)]
def before():
    """The version the setup file replaced, for lists from before the program kept track itself. Empty when it cannot be told."""
    if not getattr(sys,'frozen',False): return ''
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,KEY) as k:
            if not os.path.samefile(winreg.QueryValueEx(k,'InstallLocation')[0],os.path.dirname(sys.executable)): return ''
            return str(winreg.QueryValueEx(k,'PreviousVersion')[0])
    except OSError: return ''

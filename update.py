"""The update button: gets the newest setup file from the public releases, makes sure it is the right one, and lets it take over.
Nothing is looked up until the player presses the button."""
import hashlib, json, os, re, shutil, subprocess, sys, tempfile, urllib.request
from version import VERSION
API='https://api.github.com/repos/GrandmaJesus/deviant-master/releases/latest'; FILES='https://github.com/GrandmaJesus/deviant-master/releases/download/'; NAME='Deviant-Master-Setup.exe'
PAGE='grandmajesus.github.io/deviant-master.html'; MOST=400_000_000; TEMP=os.path.join(tempfile.gettempdir(),'Deviant Master update'); STATE={'busy':False,'pct':0,'error':'','ready':False}
def number(v): return tuple(int(x) for x in re.findall(r'\d+',str(v))[:4])
def ask(url,wait): return urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Deviant-Master','Cache-Control':'no-cache'}),timeout=wait)
def newest():
    """-> version, address, size, fingerprint and notes of the newest release"""
    try:
        with ask(API,20) as r: j=json.loads(r.read(3_000_000))
    except (OSError,ValueError): raise ValueError('Could not look for updates. Check your internet and try again.')
    try:
        a=next(a for a in j['assets'] if a['name']==NAME); v=str(j['tag_name']).lstrip('v'); d=str(a.get('digest') or ''); u=str(a['browser_download_url']); n=int(a['size'])
        if not number(v) or not re.fullmatch(r'sha256:[0-9a-f]{64}',d) or not u.startswith(FILES) or not 0<n<=MOST: raise ValueError
    except (KeyError,TypeError,ValueError,StopIteration): raise ValueError('Could not tell what the newest version is. Try again later.')
    return dict(version=v,url=u,size=n,sha=d[7:],notes=str(j.get('body') or '')[:6000])
def check():
    n=newest(); return dict(now=VERSION,version=n['version'],newer=number(n['version'])>number(VERSION),mb=round(n['size']/1e6),notes=n['notes'])
def clean():
    shutil.rmtree(TEMP,ignore_errors=True)
def download():
    """The checked setup file. Nothing is changed when anything about it is off."""
    n=newest()
    if number(n['version'])<=number(VERSION): raise ValueError('You already have the newest version.')
    clean(); os.makedirs(TEMP,exist_ok=True); f=os.path.join(TEMP,NAME); h=hashlib.sha256(); got=0
    try:
        with ask(n['url'],60) as r,open(f+'.part','wb') as o:
            while b:=r.read(1<<18):
                got+=len(b); h.update(b); o.write(b); STATE['pct']=min(99,round(100*got/n['size']))
                if got>n['size']: break
    except OSError: clean(); raise ValueError('The download stopped. Nothing was changed. Check your internet and free space, then try again.')
    if got!=n['size'] or h.hexdigest()!=n['sha']: clean(); raise ValueError('The download did not arrive in one piece, so nothing was changed. Try again.')
    os.replace(f+'.part',f); return f
def hand_over(f):
    """Starts the setup file, which waits until this program has closed, updates it and opens it again."""
    subprocess.Popen([f,'--update',os.path.dirname(sys.executable)],env={**os.environ,'PYINSTALLER_RESET_ENVIRONMENT':'1'},cwd=os.path.dirname(f),close_fds=True)

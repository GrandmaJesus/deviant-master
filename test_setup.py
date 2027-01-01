"""Tests the finished setup file: install, open, update, uninstall. It uses a folder of its own and stops if Deviant Master is already installed."""
import ctypes, os, shutil, subprocess, sys, tempfile, time, winreg
S=os.path.join(os.path.expanduser('~'),'Deviant-Master-Setup.exe'); D=os.path.join(tempfile.mkdtemp(),"Test Pläce 'x'"); K=r'Software\Microsoft\Windows\CurrentVersion\Uninstall\DeviantMaster'
lnk=os.path.join(os.environ['APPDATA'],r'Microsoft\Windows\Start Menu\Programs\Deviant Master.lnk'); k=ctypes.WinDLL('kernel32'); k.OpenMutexW.restype=ctypes.c_void_p; u=ctypes.WinDLL('user32'); u.FindWindowW.restype=ctypes.c_void_p; bad=[]
def check(what,ok): print('ok   ' if ok else 'WRONG',what,flush=True); ok or bad.append(what)
def run(*a): return subprocess.run(a,timeout=300).returncode
def same(a,b): return bool(a) and os.path.exists(a) and os.path.samefile(a,b)
def entry():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,K) as h: return os.path.normpath(winreg.QueryValueEx(h,'InstallLocation')[0])
    except OSError: return None
if k.OpenMutexW(0x100000,False,'DeviantMasterRunning') or entry() or os.path.exists(lnk): sys.exit('Deviant Master is installed or open here, so this test does not run.')
e=os.path.join(D,'Deviant Master.exe'); C=os.path.join(D,'data','catalog.json'); stale=os.path.join(D,'_internal','stale.txt')
check('installs',run(S,'--quiet',D)==0 and os.path.exists(e)); check('is listed in Windows',same(entry(),D)); check('has a shortcut',os.path.exists(lnk))
os.makedirs(os.path.dirname(C),exist_ok=True); open(C,'w').write('{"deviants":[]}'); open(stale,'w').write('x')
p=subprocess.Popen([e]); shown=False
for _ in range(60):
    time.sleep(1); shown=bool(u.FindWindowW(None,'Deviant Master'))
    if shown or p.poll() is not None: break
time.sleep(8); check('opens and stays open',shown and p.poll() is None)
check('does not update while open',run(S,'--quiet',D)!=0); check('does not uninstall while open',run(e,'--uninstall','--quiet')!=0)
subprocess.run(['taskkill','/T','/F','/PID',str(p.pid)],capture_output=True); time.sleep(3)
with winreg.OpenKey(winreg.HKEY_CURRENT_USER,K,0,winreg.KEY_SET_VALUE) as h: winreg.SetValueEx(h,'DisplayVersion',0,winreg.REG_SZ,'1.0')     # as if an old version was there
check('updates',run(S,'--quiet',D)==0 and not os.path.exists(stale)); check('keeps the list',open(C).read()=='{"deviants":[]}'); check('logs no errors',not os.path.exists(os.path.join(D,'data','errors.txt')))
with winreg.OpenKey(winreg.HKEY_CURRENT_USER,K) as h: check('remembers the version it replaced',winreg.QueryValueEx(h,'PreviousVersion')[0]=='1.0')
check('uninstalls',run(e,'--uninstall','--quiet')==0)
for _ in range(40):
    time.sleep(1)
    if os.listdir(D)==['data']: break
check('leaves only the list behind',os.listdir(D)==['data'] and os.path.exists(C)); check('is no longer listed',entry() is None); check('has no shortcut left',not os.path.exists(lnk))
shutil.rmtree(D,ignore_errors=True); sys.exit(1 if bad else 0)

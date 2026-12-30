"""Removes the program and its shortcuts. The deviant list in the data folder stays."""
import ctypes, os, subprocess, sys, winreg
KEY=r'Software\Microsoft\Windows\CurrentVersion\Uninstall\DeviantMaster'; PARTS=('_internal','Deviant Master.exe','LICENSE.txt','PRIVACY.txt')
def full(p):
    """The long form of a path: Windows can also write a folder in a short form such as RUNNER~1."""
    b=ctypes.create_unicode_buffer(32768); return b.value if ctypes.windll.kernel32.GetLongPathNameW(p,b,32768) else p
def run(quiet=False):
    if not getattr(sys,'frozen',False): return
    exe=full(os.path.abspath(sys.executable)); here=os.path.dirname(exe); say=lambda t,k:ctypes.windll.user32.MessageBoxW(None,t,'Deviant Master',k)
    k=ctypes.WinDLL('kernel32',use_last_error=True); keep=k.CreateMutexW(None,False,'DeviantMasterRunning')
    if ctypes.get_last_error()==183:
        if not quiet: say('Deviant Master is open. Close it first.',48)
        sys.exit(1)
    if not quiet and say('Remove Deviant Master from this PC?\n\nYour deviant list stays in the data folder:\n'+os.path.join(here,'data'),36)!=6: return
    s="foreach($f in 'Programs','Desktop'){$p=Join-Path ([Environment]::GetFolderPath($f)) 'Deviant Master.lnk'; if(Test-Path -LiteralPath $p){$t=(New-Object -ComObject WScript.Shell).CreateShortcut($p).TargetPath; if($t -eq $env:DM_EXE){Remove-Item -LiteralPath $p}}}"
    subprocess.run(['powershell','-NoProfile','-ExecutionPolicy','Bypass','-Command',s],env={**os.environ,'DM_EXE':exe},creationflags=0x08000000,timeout=60)
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,KEY) as r: same=os.path.normcase(full(winreg.QueryValueEx(r,'InstallLocation')[0]))==os.path.normcase(here)
        if same: winreg.DeleteKey(winreg.HKEY_CURRENT_USER,KEY)
    except OSError: pass
    # Windows keeps a running program locked, so its own files go just after it has closed. Only these names are ever removed.
    s="Wait-Process -Id $env:DM_PID -Timeout 30 -ErrorAction SilentlyContinue; Start-Sleep 1; foreach($n in $env:DM_PARTS -split '\\|'){$p=Join-Path $env:DM_DIR $n; if(Test-Path -LiteralPath $p){Remove-Item -LiteralPath $p -Recurse -Force}}; if(-not (Get-ChildItem -LiteralPath $env:DM_DIR -Force)){Remove-Item -LiteralPath $env:DM_DIR}"
    e={k:v for k,v in os.environ.items() if not k.startswith(('_PYI','_MEI'))}
    subprocess.Popen(['powershell','-NoProfile','-ExecutionPolicy','Bypass','-Command',s],env={**e,'DM_PID':str(os.getpid()),'DM_DIR':here,'DM_PARTS':'|'.join(PARTS)},creationflags=0x08000000,cwd=os.environ.get('SystemRoot','C:\\'))
    if not quiet: say('Deviant Master was removed. Your deviant list is still in\n'+os.path.join(here,'data'),64)
    os._exit(0)

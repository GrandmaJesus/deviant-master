"""The setup file: one exe that puts Deviant Master on a PC, updates it, and never touches the list in its data folder."""
import ctypes, os, queue, shutil, subprocess, sys, threading, time, winreg, zipfile
APP='Deviant Master'; EXE=APP+'.exe'; KEY=r'Software\Microsoft\Windows\CurrentVersion\Uninstall\DeviantMaster'
from version import VERSION
HERE=os.path.dirname(os.path.abspath(__file__)); NOWIN=0x08000000

def running():
    k=ctypes.WinDLL('kernel32',use_last_error=True); k.OpenMutexW.restype=ctypes.c_void_p; h=k.OpenMutexW(0x100000,False,'DeviantMasterRunning')
    if h: k.CloseHandle(ctypes.c_void_p(h))
    return bool(h)
def webview2():
    """Deviant Master draws its window with this part of Windows. Nearly every PC has it."""
    g=r'Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}'
    for root,p in((winreg.HKEY_LOCAL_MACHINE,'SOFTWARE\\WOW6432Node\\'+g),(winreg.HKEY_LOCAL_MACHINE,'SOFTWARE\\'+g),(winreg.HKEY_CURRENT_USER,'Software\\'+g)):
        try:
            with winreg.OpenKey(root,p) as k:
                if winreg.QueryValueEx(k,'pv')[0] not in('','0.0.0.0'): return True
        except OSError: pass
    return False
def shortcuts(to,desktop):
    s="$w=New-Object -ComObject WScript.Shell; foreach($f in $env:DM_WHERE -split ','){$l=$w.CreateShortcut((Join-Path ([Environment]::GetFolderPath($f)) 'Deviant Master.lnk')); $l.TargetPath=Join-Path $env:DM_TO 'Deviant Master.exe'; $l.WorkingDirectory=$env:DM_TO; $l.Save()}"
    subprocess.run(['powershell','-NoProfile','-ExecutionPolicy','Bypass','-Command',s],env={**os.environ,'DM_TO':to,'DM_WHERE':'Programs,Desktop' if desktop else 'Programs'},creationflags=NOWIN,check=True,timeout=60)
def full(p):
    """The long form of a path: Windows can also write a folder in a short form such as RUNNER~1."""
    b=ctypes.create_unicode_buffer(32768); return b.value if ctypes.windll.kernel32.GetLongPathNameW(p,b,32768) else p
def install(to,desktop=True,tell=lambda p:None):
    if running(): raise RuntimeError('Deviant Master is open. Close it, then press Install again.')
    os.makedirs(to,exist_ok=True); to=full(os.path.abspath(to)); new,old=os.path.join(to,'_new'),os.path.join(to,'_old')
    for d in(new,old): shutil.rmtree(d,ignore_errors=True)
    with zipfile.ZipFile(os.path.join(HERE,'program.zip')) as z:                  # everything is unpacked first, so a failed update leaves the old one working
        L=z.infolist(); size=sum(i.file_size for i in L) or 1; done=0
        if shutil.disk_usage(to).free<size*1.2: raise RuntimeError('There is not enough free space on this drive. Deviant Master needs about 350 MB.')
        for i in L: z.extract(i,new); done+=i.file_size; tell(done/size)
    os.makedirs(old); moved=[]
    try:
        for n in os.listdir(new):
            if os.path.exists(os.path.join(to,n)): os.rename(os.path.join(to,n),os.path.join(old,n)); moved.append(n)
            os.rename(os.path.join(new,n),os.path.join(to,n))
    except OSError:
        for n in moved:
            if os.path.exists(os.path.join(to,n)): os.rename(os.path.join(to,n),os.path.join(new,n+'.failed'))
            os.rename(os.path.join(old,n),os.path.join(to,n))
        raise
    for d in(new,old): shutil.rmtree(d,ignore_errors=True)
    shortcuts(to,desktop); exe=os.path.join(to,EXE)
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER,KEY) as k:
        try:                                                     # the version this replaces, so the program can show what changed since
            was=winreg.QueryValueEx(k,'DisplayVersion')[0]
            if was!=VERSION: winreg.SetValueEx(k,'PreviousVersion',0,winreg.REG_SZ,was)
        except OSError: pass
        for n,v in(('DisplayName',APP),('DisplayVersion',VERSION),('Publisher','GrandmaJesus'),('DisplayIcon',exe),('InstallLocation',to),('UninstallString',f'"{exe}" --uninstall'),('URLInfoAbout','https://grandmajesus.github.io/deviant-master.html')): winreg.SetValueEx(k,n,0,winreg.REG_SZ,v)
        for n,v in(('NoModify',1),('NoRepair',1),('EstimatedSize',size//1024)): winreg.SetValueEx(k,n,0,winreg.REG_DWORD,v)
def place():
    """Where it is already installed, or the usual place."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,KEY) as k: p=winreg.QueryValueEx(k,'InstallLocation')[0]
        if os.path.exists(os.path.join(p,EXE)): return p
    except OSError: pass
    return os.path.join(os.path.expanduser('~'),APP)

def window(auto=''):
    """auto: the folder to update right away, for the update button inside the program"""
    import tkinter as tk
    from tkinter import ttk
    ctypes.windll.shcore.SetProcessDpiAwareness(1); w=tk.Tk(); w.title('Deviant Master Setup'); w.iconbitmap(os.path.join(HERE,'icon.ico')); w.resizable(False,False)
    bg,ink,dim,go='#101514','#eef4f2','#9fb0ab','#4fd1b5'; w.configure(bg=bg,padx=34,pady=26); q=queue.Queue(); to=auto or place(); had=os.path.exists(os.path.join(to,EXE)); s=w.winfo_fpixels('1i')/96; wrap=int(440*s)
    lab=lambda t,c=ink,f=('Segoe UI',11): tk.Label(w,text=t,bg=bg,fg=c,font=f,justify='left',anchor='w',wraplength=wrap)
    lab('Deviant Master',go,('Segoe UI Semibold',22)).pack(fill='x'); msg=lab('Deviant Master is already on this PC. This updates it and keeps your deviant list.' if had else 'This puts Deviant Master on your PC. It takes less than a minute.'); msg.pack(fill='x',pady=(6,10))
    lab('It goes in '+to,dim,('Segoe UI',10)).pack(fill='x'); desk=tk.BooleanVar(value=not auto); c=tk.Checkbutton(w,text='Add a desktop shortcut',variable=desk,bg=bg,fg=ink,selectcolor='#1d2624',activebackground=bg,activeforeground=ink,font=('Segoe UI',11),bd=0,highlightthickness=0); c.pack(anchor='w',pady=(10,12))
    bar=ttk.Progressbar(w,length=wrap,maximum=1); bar.pack(fill='x',pady=(0,16)); b=tk.Button(w,text='Update' if had else 'Install',bg=go,fg='#06201a',activebackground='#74e0c8',font=('Segoe UI Semibold',12),relief='flat',padx=26,pady=7,cursor='hand2'); b.pack(anchor='e'); busy=[False]
    def work():
        try:
            for _ in range(120 if auto else 0):                       # the program is still closing
                if not running(): break
                time.sleep(.5)
            install(to,desk.get(),lambda p:q.put(('bar',p))); q.put(('done',''))
        except Exception as e: q.put(('error',str(e) if isinstance(e,RuntimeError) else f'It could not be installed.\n{e}'))
    def start(): busy[0]=True; b.config(state='disabled'); c.config(state='disabled'); msg.config(text='Installing...',fg=ink); threading.Thread(target=work,daemon=True).start()
    def launch(): os.environ['PYINSTALLER_RESET_ENVIRONMENT']='1'; os.startfile(os.path.join(to,EXE)); w.destroy()
    def look():
        while not q.empty():
            k,v=q.get()
            if k=='bar': bar['value']=v
            else:
                busy[0]=False; b.config(state='normal'); msg.config(text=v or 'Done. Deviant Master is ready.',fg='#ff9c8a' if v else ink)
                if k=='done' and auto: return launch()
                if k=='done': b.config(text='Open Deviant Master',command=launch); c.pack_forget()
                else: c.config(state='normal')
        w.after(80,look)
    b.config(command=start); w.protocol('WM_DELETE_WINDOW',lambda: None if busy[0] else w.destroy())
    if not webview2(): msg.config(text='Your PC is missing Microsoft Edge WebView2, which Deviant Master needs to show its window. Get it free from Microsoft first: search for "WebView2 Runtime download".',fg='#ffce7a')
    elif auto: c.pack_forget(); start()
    look(); w.update_idletasks(); w.geometry(f'+{(w.winfo_screenwidth()-w.winfo_reqwidth())//2}+{(w.winfo_screenheight()-w.winfo_reqheight())//3}'); w.mainloop()

if __name__=='__main__':
    a=sys.argv[1:]
    if '--quiet' in a:                                                # setup.exe --quiet [folder]: no window, no desktop shortcut
        try: install(next((os.path.abspath(x) for x in a if not x.startswith('--')),place()),False)
        except Exception as e: open(os.path.join(os.environ['TEMP'],'Deviant Master setup error.txt'),'w',encoding='utf8').write(repr(e)); sys.exit(1)
    elif '--update' in a and a[-1]!='--update': window(os.path.abspath(a[-1]))
    else: window()

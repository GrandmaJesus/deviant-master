"""Builds the Windows program into "Deviant Master" in the user's home folder. An existing data folder there is kept."""
import os, shutil, subprocess, sys
here=os.path.dirname(os.path.abspath(__file__)); home=os.path.expanduser('~'); work=os.path.join(home,'.deviant_catalog_env','build'); out=os.path.join(home,'Deviant Master')
a=[sys.executable,'-m','PyInstaller','--noconfirm','--windowed','--name','Deviant Master','--icon',os.path.join(here,'icon.ico'),'--distpath',os.path.join(work,'dist'),'--workpath',os.path.join(work,'work'),'--specpath',work,'--collect-data','rapidocr_onnxruntime','--log-level','WARN']
for f in('page.html','known_traits.csv','known_species.csv','best_traits.csv','ranks.csv','variants.csv','trait_points.csv','trusted.json','icon.ico','NOTES.md'): a+=['--add-data',os.path.join(here,f)+os.pathsep+'.']
a+=['--add-data',os.path.join(here,'templates')+os.pathsep+'templates',os.path.join(here,'app.py')]
subprocess.run(a,check=True)
os.makedirs(out,exist_ok=True); shutil.rmtree(os.path.join(out,'_internal'),ignore_errors=True); shutil.copytree(os.path.join(work,'dist','Deviant Master'),out,dirs_exist_ok=True); print('Built',out)
import zipfile
d=os.path.join(work,'dist','Deviant Master'); z=os.path.join(work,'program.zip'); setup='Deviant-Master-Setup'    # the fresh build only, never the data folder
with zipfile.ZipFile(z,'w',zipfile.ZIP_LZMA) as f:
    for r,_,F in os.walk(d):
        for n in F: f.write(os.path.join(r,n),os.path.relpath(os.path.join(r,n),d))
    for n,t in(('LICENSE','LICENSE.txt'),('PRIVACY.md','PRIVACY.txt')):
        if os.path.exists(os.path.join(here,n)): f.write(os.path.join(here,n),t)
b=[sys.executable,'-m','PyInstaller','--noconfirm','--onefile','--windowed','--name',setup,'--icon',os.path.join(here,'icon.ico'),'--distpath',os.path.join(work,'dist'),'--workpath',os.path.join(work,'work'),'--specpath',work,'--log-level','WARN']
for p in(z,os.path.join(here,'icon.ico')): b+=['--add-data',p+os.pathsep+'.']
subprocess.run(b+[os.path.join(here,'install.py')],check=True)
shutil.copy2(os.path.join(work,'dist',setup+'.exe'),home); print('Made',os.path.join(home,setup+'.exe'))

"""Builds the Windows program into "Deviant Master" in the user's home folder. An existing data folder there is kept."""
import os, shutil, subprocess, sys
here=os.path.dirname(os.path.abspath(__file__)); home=os.path.expanduser('~'); work=os.path.join(home,'.deviant_catalog_env','build'); out=os.path.join(home,'Deviant Master')
a=[sys.executable,'-m','PyInstaller','--noconfirm','--windowed','--name','Deviant Master','--icon',os.path.join(here,'icon.ico'),'--distpath',os.path.join(work,'dist'),'--workpath',os.path.join(work,'work'),'--specpath',work,'--collect-data','rapidocr_onnxruntime','--log-level','WARN']
for f in('page.html','known_traits.csv','known_species.csv','best_traits.csv','ranks.csv','variants.csv','trait_points.csv','icon.ico'): a+=['--add-data',os.path.join(here,f)+os.pathsep+'.']
a+=['--add-data',os.path.join(here,'templates')+os.pathsep+'templates',os.path.join(here,'app.py')]
subprocess.run(a,check=True)
os.makedirs(out,exist_ok=True); shutil.rmtree(os.path.join(out,'_internal'),ignore_errors=True); shutil.copytree(os.path.join(work,'dist','Deviant Master'),out,dirs_exist_ok=True); print('Built',out)
import zipfile
z=os.path.join(home,'Deviant Master.zip'); d=os.path.join(work,'dist')                  # the fresh build only, never the data folder
with zipfile.ZipFile(z,'w',zipfile.ZIP_DEFLATED,compresslevel=3) as f:
    for r,_,F in os.walk(os.path.join(d,'Deviant Master')):
        for n in F: f.write(os.path.join(r,n),os.path.relpath(os.path.join(r,n),d))
print('Made',z)

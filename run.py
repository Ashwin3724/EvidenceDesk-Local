"""One-command local launcher. First run installs dependencies into .venv."""
from pathlib import Path
import hashlib
import os
import subprocess
import sys
import threading
import time
import webbrowser
import venv

root=Path(__file__).resolve().parent
os.chdir(root)
env=root/'.venv'
python=env/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
if not python.exists():
    print('Creating a local virtual environment…',flush=True)
    venv.EnvBuilder(with_pip=True).create(env)
requirements=root/'requirements.txt'
stamp=env/'evidencedesk-requirements.sha256'
digest=hashlib.sha256(requirements.read_bytes()).hexdigest()
if not stamp.exists() or stamp.read_text().strip()!=digest:
    print('Installing dependencies (an internet connection may be required on first run)…',flush=True)
    try:subprocess.run([str(python),'-m','pip','install','-r',str(requirements)],check=True)
    except subprocess.CalledProcessError:
        print('Installation failed. Check your connection and run python run.py again.',file=sys.stderr);sys.exit(1)
    stamp.write_text(digest)
# Respect simple local settings before app startup; the app itself loads full dotenv syntax.
import re
values={}
if (root/'.env').exists():
    for line in (root/'.env').read_text().splitlines():
        match=re.fullmatch(r'\s*(PORT|SEMANTIC_SEARCH)\s*=\s*[\"\']?([^#\"\'\s]+)[\"\']?\s*(?:#.*)?',line)
        if match: values[match.group(1)]=match.group(2)
if '--semantic' in sys.argv:
    os.environ['SEMANTIC_SEARCH']='true'
semantic=os.environ.get('SEMANTIC_SEARCH',values.get('SEMANTIC_SEARCH','false')).lower() in ('true','1','yes')
if semantic:
    optional=root/'requirements-semantic.txt'
    semantic_stamp=env/'evidencedesk-semantic.sha256'
    optional_hash=hashlib.sha256(optional.read_bytes()).hexdigest()
    if not semantic_stamp.exists() or semantic_stamp.read_text().strip()!=optional_hash:
        print('Installing optional local semantic-search dependencies…',flush=True)
        try:subprocess.run([str(python),'-m','pip','install','-r',str(optional)],check=True)
        except subprocess.CalledProcessError:
            print('Semantic dependencies could not be installed. Disable SEMANTIC_SEARCH or retry online.',file=sys.stderr);sys.exit(1)
        semantic_stamp.write_text(optional_hash)
try:
    port=int(os.environ.get('PORT',values.get('PORT','8000')))
    if not 1<=port<=65535:raise ValueError()
except ValueError:
    print('PORT must be between 1 and 65535.',file=sys.stderr);sys.exit(1)
url=f'http://127.0.0.1:{port}/'
print(f'Opening EvidenceDesk at {url} — press Ctrl+C to stop.',flush=True)
if '--no-browser' not in sys.argv:
    def open_browser():time.sleep(1.5);webbrowser.open(url)
    threading.Thread(target=open_browser,daemon=True).start()
try:sys.exit(subprocess.call([str(python),'-m','uvicorn','app.main:app','--host','127.0.0.1','--port',str(port)]))
except KeyboardInterrupt:pass

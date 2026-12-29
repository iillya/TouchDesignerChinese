"""Installer test ownership includes child processes after their parent exits."""
import sys
sys.dont_write_bytecode = True
import json
from pathlib import Path
import tempfile
import time
from installer_boundary import private_process

child = "import pathlib,sys,time; time.sleep(1); pathlib.Path(sys.argv[1]).write_text('owned child complete', encoding='utf-8')"
parent = "import subprocess,sys; subprocess.Popen([sys.executable, '-B', '-c', sys.argv[1], sys.argv[2]])"
with tempfile.TemporaryDirectory(prefix='TDChinese-installer-lifetime-') as temporary:
    marker = Path(temporary) / 'completed.txt'
    began = time.monotonic()
    code = private_process(Path(sys.executable), ['-B', '-c', parent, child, str(marker)])
    completed_on_return = marker.is_file()
    elapsed = time.monotonic() - began
    # Clean up the deliberately delayed child even when reproducing the old
    # parent-only wait; the marker directory must not vanish underneath it.
    deadline = time.monotonic() + 10
    while not marker.exists() and time.monotonic() < deadline:
        time.sleep(.05)
    print(json.dumps({'parentExit': code, 'childCompletedBeforeReturn': completed_on_return,
                      'seconds': round(elapsed, 3)}))
    assert code == 0 and completed_on_return and marker.read_text('utf-8') == 'owned child complete'

#!/usr/bin/env python3
"""Start the local Constellation map using workstation Python."""
import os
from pathlib import Path
if __name__=='__main__':
    os.environ['CONSTELLATION_HOSTED']='0'
    os.environ.setdefault('CONSTELLATION_EDITION','store')
    os.environ.setdefault('CONSTELLATION_STATE_DIR',str(Path.home()/'.local/share/progretech-development/pt038-constellation'/os.environ['CONSTELLATION_EDITION']))
    from web import app
    port=int(os.environ.get('PORT','8781'))
    print(f'Open Constellation at http://127.0.0.1:{port}/',flush=True)
    app.run(host='127.0.0.1',port=port,debug=False)

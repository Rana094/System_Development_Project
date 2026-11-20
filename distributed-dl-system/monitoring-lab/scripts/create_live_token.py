"""Create a new private monitoring token inside this project; never overwrite."""
import os
from pathlib import Path
import secrets
import sys
ROOT=Path(__file__).resolve().parents[1]
if len(sys.argv)!=2:raise SystemExit('Usage: python scripts/create_live_token.py var/secrets/live-admin.token')
path=(ROOT/Path(sys.argv[1])).resolve()
if not path.is_relative_to(ROOT/'var') or path==ROOT/'var':raise SystemExit('Token path must stay under monitoring-lab/var')
path.parent.mkdir(parents=True,exist_ok=True)
fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
with os.fdopen(fd,'w') as stream:stream.write(secrets.token_urlsafe(32)+'\n')
print('Created a new private token file; contents not printed.')

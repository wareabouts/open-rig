"""Prepare the already-reviewed cached Arduino archive; no download or installer."""
from pathlib import Path, PurePosixPath
import hashlib, zipfile
archive=Path.home()/'Library/Arduino15/staging/libraries/NimBLE_Arduino-2.5.2.zip'
expected='4f4f733034b24ad573fcd3603ade90fd0c874415b1bf19cad1a04233e5db21c8'
if hashlib.sha256(archive.read_bytes()).hexdigest()!=expected:
 raise SystemExit('NimBLE archive differs from reviewed checksum. Stop and review the dependency.')
target=Path('/tmp/open-rig-verified-libraries')
with zipfile.ZipFile(archive) as z:
 if any('..' in PurePosixPath(n).parts or n.startswith('/') for n in z.namelist()):
  raise SystemExit('Unsafe archive path')
 z.extractall(target)
print(target/'NimBLE_Arduino-2.5.2')

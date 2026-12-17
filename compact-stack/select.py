"""Select only known positive stateless samples from the pinned v.1.1 release."""
import hashlib
import json
import struct
import sys
from pathlib import Path

assert __debug__
sys.path.insert(0, str(Path.cwd()))
from common import fixture_data, mod

records = []
for group in ('upstream', 'integration', 'supplement', 'boundary'):
    for r in json.loads(Path(f'tests/{group}.json').read_text()):
        if r.get('valid', True) and len(r['signature']) == 2 * 5777:
            records.append(tuple(bytes.fromhex(r[k]) for k in ('message', 'signature', 'ctx', 'pubkey')))
for row in fixture_data():
    v = row['arms']['sl']
    records.append((v['msg'], v['sig'], b'', v['pk']))

assert len(records) == 22
reference = mod('stock')
with open('positive.dat', 'xb') as out:
    for msg, sig, ctx, pk in records:
        assert len(sig) == 5777 and sig[0] == 255 and len(pk) == 48
        assert reference.shrincs_verify(msg, sig, ctx, pk) is True
        out.write(struct.pack('<II', len(msg), len(ctx)) + pk + sig + msg + ctx)
print('22 positive stateless records verified by the pinned Python reference.')
print(hashlib.sha256(Path('positive.dat').read_bytes()).hexdigest(), ' positive.dat')

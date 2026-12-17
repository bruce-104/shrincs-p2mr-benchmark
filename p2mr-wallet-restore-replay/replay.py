#!/usr/bin/env python3
"""Replay the fixed six-output synthetic funding chain on the Ark-0 M5 binary."""
import argparse, base64, contextlib, hashlib, http.client, json, socket
import os, re, subprocess, tempfile, time
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
ARK_BINARY = '3927523aa69ba6b7ee7a14f31fdef21632acffc7a66938ed9ba1ebf894105988'

class RPCError(RuntimeError):
    pass

@contextlib.contextmanager
def node(binary, genesis):
    with tempfile.TemporaryDirectory(prefix='mixed_p2mr_') as directory:
        with socket.socket() as s:
            s.bind(('127.0.0.1',0)); port=s.getsockname()[1]
        args=[str(binary),'-regtest','-networkactive=0','-listen=0','-listenonion=0',
              '-dnsseed=0','-fixedseeds=0','-discover=0','-natpmp=0',
              '-rpcbind=127.0.0.1','-rpcallowip=127.0.0.1','-rpcport='+str(port),
              '-datadir='+directory,'-nosettings','-persistmempool=0','-printtoconsole=1','-assumevalid=0']
        logpath=Path(directory)/'node.log'
        cookie=Path(directory)/'regtest/.cookie'
        with logpath.open('w') as log:
            p=subprocess.Popen(args,cwd=directory,stdout=log,stderr=log,
                               env={**os.environ,'HOME':directory,'LC_ALL':'C.UTF-8'})
            def rpc(method,*params,wallet=None,**named):
                assert not (params and named)
                auth=base64.b64encode(cookie.read_bytes().strip()).decode()
                c=http.client.HTTPConnection('127.0.0.1',port,timeout=12)
                try:
                    c.request('POST','/wallet/'+wallet if wallet else '/',
                              json.dumps(dict(jsonrpc='2.0',id=1,method=method,params=named or params)),
                              {'Authorization':'Basic '+auth,'Content-Type':'application/json'})
                    response=json.loads(c.getresponse().read(),parse_float=Decimal)
                    if response.get('error') is not None: raise RPCError(method,response['error'])
                    return response['result']
                finally: c.close()
            try:
                for _ in range(150):
                    if p.poll() is not None: raise RuntimeError(logpath.read_text(errors='replace')[-2500:])
                    try:
                        if cookie.exists() and rpc('getblockhash',0)==genesis: break
                    except (OSError,RPCError): pass
                    time.sleep(.04)
                else: raise RuntimeError('Daemon did not start')
                assert rpc('getblockcount')==0 and rpc('getblockchaininfo')['chain']=='regtest'
                assert not rpc('getnetworkinfo')['networkactive'] and rpc('getnetworkinfo')['connections']==0
                yield rpc,Path(directory)
            finally:
                if p.poll() is None:
                    try: rpc('stop')
                    except (OSError,RPCError): p.terminate()
                p.wait(timeout=18)
            assert p.returncode==0

def sats(amount):
    x=amount*100_000_000
    assert x==int(x)
    return int(x)

def normalize(rows):
    ans={f"{a['txid']}:{a['vout']}":dict(sats=sats(a['amount']),spk=a['scriptPubKey']) for a in rows}
    assert len(ans)==len(rows)
    return ans

def tagged(tag, msg):
    th=hashlib.sha256(tag.encode()).digest()
    return hashlib.sha256(th+th+msg).digest()

def leaf(script):
    assert len(script)<253
    return tagged('TapLeaf',bytes((0xc0,len(script)))+script)

def branch(a,b):
    return tagged('TapBranch',b''.join(sorted((a,b))))

def script_roots(row):
    n,k,same=re.findall(r'pk\(([0-9a-f]{64})\)',row['desc'])
    assert n==same
    a,b=(bytes.fromhex('20'+x+'ac') for x in (n,k))
    exact=bytes.fromhex(row['exact_leaf_hex'])
    assert exact==bytes.fromhex('56b275')+a
    candidate=bytes.fromhex('56b269')+a
    return tuple('5220'+branch(leaf(a),branch(leaf(b),leaf(c))).hex() for c in (exact,candidate))

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--ark0-bitcoind',required=True,type=Path)
    ap.add_argument('--output',required=True,type=Path)
    opts=ap.parse_args()
    binary=opts.ark0_bitcoind.resolve()
    digest=hashlib.sha256(binary.read_bytes()).hexdigest()
    if digest!=ARK_BINARY: raise SystemExit('Bitcoind hash does not match the pinned Ark-0 M5 release')
    fixture=json.loads((HERE/'fixture.json').read_text())
    expected={k:{f:x[f] for f in ('spk','sats')} for k,x in fixture['expected'].items()}
    old={k:expected[k] for k,x in fixture['expected'].items() if x['version']==1}
    with node(binary,fixture['genesis']) as (rpc,tmp):
        for raw in (HERE/'funding-blocks.hex').read_text().splitlines():
            assert rpc('submitblock',raw) is None
        assert rpc('getbestblockhash')==fixture['tip'] and rpc('getblockcount')==102
        assert rpc('getdeploymentinfo')['deployments']['p2mr']['active']
        assert rpc('getrawmempool')==[]
        for outpoint,out in expected.items():
            txid,i=outpoint.split(':')
            coin=rpc('gettxout',txid,int(i),False)
            assert coin['scriptPubKey']['hex']==out['spk'] and sats(coin['value'])==out['sats']
        def resolve(desc):
            d=rpc('getdescriptorinfo',desc)['descriptor']
            a,=rpc('deriveaddresses',d)
            return d,a,rpc('validateaddress',a)['scriptPubKey']
        old_exact=[]; new_equiv=[]; new_rows={}; rawleaf_errors={}
        for i,row in fixture['catalog'][0].items():
            descriptor, addr, spk = resolve(row['desc'])
            assert (addr,spk)==(row['addr'],row['spk'])
            old_exact.append(descriptor)
        for i,row in fixture['catalog'][1].items():
            descriptor, addr, spk = resolve(row['desc'])
            assert (row['spk'],spk)==script_roots(row)
            assert spk!=row['spk'] and addr!=row['addr']
            new_equiv.append(descriptor)
            new_rows[i]=dict(expected_spk=row['spk'],derived_spk=spk,
                             expected_address=row['addr'],derived_address=addr)
            try: resolve(row['rawleaf_desc'])
            except RPCError as e: rawleaf_errors[i]=e.args[1]
            else: raise AssertionError('Nested raw() now accepted; recheck exact equivalence')
        def install(name,descs):
            rows=[dict(desc=d,timestamp=0,active=False) for d in descs]
            assert all(r['success'] for r in rpc('importdescriptors',rows,wallet=name))
            return normalize(rpc('listunspent',1,wallet=name))
        for name in ['native_watch','raw_control']:
            rpc('createwallet',wallet_name=name,disable_private_keys=True,blank=True)
        assert install('native_watch',old_exact)==old
        assert install('native_watch',new_equiv)==old
        rpc('unloadwallet','native_watch')
        rpc('loadwallet','native_watch')
        assert normalize(rpc('listunspent',1,wallet='native_watch'))==old
        bd=tmp/'native.sqlite'
        rpc('backupwallet',str(bd),wallet='native_watch')
        rpc('restorewallet','native_restored',str(bd))
        assert normalize(rpc('listunspent',1,wallet='native_restored'))==old
        # Separately prove every remaining coin exists and is discoverable.
        raw=[rpc('getdescriptorinfo','raw('+x['spk']+')')['descriptor']
             for x in [*fixture['catalog'][0].values(),*fixture['catalog'][1].values()]]
        assert install('raw_control',raw)==expected
        assert rpc('getrawmempool')==[] and rpc('getbestblockhash')==fixture['tip']
        result=dict(ark_bitcoind_sha256=digest,version=rpc('getnetworkinfo')['subversion'],
          height=rpc('getblockcount'),tip=fixture['tip'],old_exact_scripts=20,new_exact_scripts=0,
          native_watch_only=old,raw_watch_only_control=expected,new_candidate=new_rows,
          nested_raw_leaf_errors=rawleaf_errors,new_spend_submitted=False)
    out=opts.output
    with out.open('x') as f:
        f.write(json.dumps(result,indent=2,sort_keys=True)+'\n')
    print(f"Ark-0 native tmr() exact: 3/6 outpoints; raw() control: 6/6. See {out}.")
if __name__=='__main__': main()

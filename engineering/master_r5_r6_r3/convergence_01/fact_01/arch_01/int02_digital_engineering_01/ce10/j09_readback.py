"""Read-only full-byte remote SHA-256 readback of JOINT-09 archives at commit P."""
import sys, urllib.request, hashlib
sys.path.insert(0, 'ce10')
from base10 import *

def fetch_full_bytes(url, expected_len, chunk=1024*1024, max_retries=5):
    buf = bytearray()
    attempts = []
    for attempt in range(max_retries):
        req = urllib.request.Request(url, headers={'User-Agent': 'HALO-JOINT10-Readback/1.0'})
        if buf:
            req.add_header('Range', f'bytes={len(buf)}-')
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                status = resp.status
                while True:
                    data = resp.read(chunk)
                    if not data:
                        break
                    buf.extend(data)
            attempts.append(dict(attempt=attempt + 1, status=status, bytes_so_far=len(buf)))
            if len(buf) >= expected_len:
                break
        except Exception as e:
            attempts.append(dict(attempt=attempt + 1, error=str(e), bytes_so_far=len(buf)))
            time.sleep(1.5)
    return bytes(buf), attempts

def main():
    base_url = f'https://raw.githubusercontent.com/yfei7131-source/aiar-/{P}/{scope}/deliveries/JOINT-09/'
    out_doc = dict(P=P, checked_utc=now(), scope=scope + '/deliveries/JOINT-09/', archives={})
    all_ok = True
    for name in ['HALO_INT02_JOINT_09_DELIVERY.zip', 'HALO_INT02_JOINT_09_ENGINEERING.zip']:
        local_bytes = (D / 'deliveries/JOINT-09' / name).read_bytes()
        exp = info(local_bytes)
        url = base_url + name
        raw, attempts = fetch_full_bytes(url, len(local_bytes))
        act = info(raw)
        ok = (act == exp)
        if not ok:
            all_ok = False
        out_doc['archives'][name] = dict(url=url, expected=exp, actual=act, verified=ok, attempts=attempts)
        print(name, 'verified=', ok, 'bytes=', len(raw), '/', len(local_bytes), flush=True)
    out_doc['status'] = 'REMOTE_VERIFIED' if all_ok else 'PARTIAL'
    put('J09_READBACK.json', out_doc)
    print('J09_READBACK status:', out_doc['status'])

if __name__ == '__main__':
    main()

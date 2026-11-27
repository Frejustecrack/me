import json, urllib.request, traceback, re

BASE='https://e144b6e1-6cb8-43e4-a1eb-527ca522abe4.redx.site'
UA='Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36'
out=[]
def log(k,v=''):
    out.append(k+'='+ (v if isinstance(v,str) else json.dumps(v)))
def get(path):
    r=urllib.request.Request(BASE+path, headers={'User-Agent':UA})
    try:
        with urllib.request.urlopen(r, timeout=30) as resp:
            return resp.status, resp.read().decode('utf-8','replace')
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode('utf-8','replace')[:800]
    except Exception as e:
        return -1, 'ERR '+repr(e)
try:
    for i in range(3):
        s,b=get('/')
        m=re.findall(r'/assets/[a-zA-Z0-9_.-]+\.js', b)
        log(f'ROOT{i}', f"{s} len={len(b)} assets={m[:3]} frp={'frp' in b[:200]}")
    for i in range(3):
        s,b=get('/assets/index-BKt2aAce.js')
        log(f'JS{i}', f"{s} len={len(b)} head={b[:120]!r}")
except Exception:
    out.append('FATAL '+traceback.format_exc())
open('pt-probe2.txt','w').write('\n\n'.join(out))

import socket, ssl, time, re, json, pathlib, concurrent.futures
from collections import Counter
HOST = "edt3.liwudi.cc.cd"
CTX = ssl.create_default_context(); CTX.check_hostname = False
lines = [l.strip() for l in pathlib.Path("candidates.txt").read_text().splitlines() if l.strip()]
def parse(line):
    m = re.match(r'^(\d+\.\d+\.\d+\.\d+):(\d+)(?:#(.*))?$', line)
    return (m.group(1), int(m.group(2)), m.group(3) or "", line) if m else None
cands = [p for p in map(parse, lines) if p]
def test(c):
    ip, port, remark, line = c; t0 = time.time()
    try:
        s = socket.create_connection((ip, port), timeout=8)
        ss = CTX.wrap_socket(s, server_hostname=HOST); tls = round((time.time()-t0)*1000)
        ss.settimeout(8)
        ss.sendall(f"GET / HTTP/1.1\r\nHost: {HOST}\r\nUser-Agent: Mozilla/5.0\r\nConnection: close\r\n\r\n".encode())
        data = b""
        while len(data) < 8192:
            ch = ss.recv(8192)
            if not ch: break
            data += ch
        total = round((time.time()-t0)*1000); ss.close()
        txt = data.decode('iso-8859-1', errors='ignore')
        m = re.match(r'HTTP/[\d.]+ (\d+)', txt); code = int(m.group(1)) if m else 0
        ray = re.search(r'cf-ray:\s*([^\r\n]+)', txt, re.I); ray = ray.group(1).strip() if ray else ""
        colo = ray.rsplit('-',1)[-1] if '-' in ray else ""
        srv = re.search(r'server:\s*([^\r\n]+)', txt, re.I); srv = srv.group(1).strip() if srv else ""
        return dict(line=line, ip=ip, port=port, remark=remark, ok=(code==200 and srv.lower()=="cloudflare"), code=code, total_ms=total, tls_ms=tls, colo=colo)
    except Exception as e:
        return dict(line=line, ip=ip, port=port, remark=remark, ok=False, code=0, total_ms=round((time.time()-t0)*1000), error=(type(e).__name__+": "+str(e)[:80]))
res = []
with concurrent.futures.ThreadPoolExecutor(max_workers=32) as ex:
    res = list(ex.map(test, cands))
pathlib.Path("results.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
ok = [r for r in res if r['ok']]
print(f"total={len(res)} ok={len(ok)} colos={Counter(r['colo'] for r in ok).most_common(10)}")

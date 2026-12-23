from playwright.sync_api import sync_playwright
import http.server, threading, functools, os

os.makedirs("/tmp/srv", exist_ok=True)
open("/tmp/srv/index.html","w").write("<!doctype html><title>t</title>")
H = functools.partial(http.server.SimpleHTTPRequestHandler, directory="/tmp/srv")
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 8765), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()

with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"])
    pg = b.new_page()
    pg.goto("http://127.0.0.1:8765/index.html")
    res = pg.evaluate("""async () => {
      const url = "https://rest.ensembl.org/sequence/region/danio_rerio/1:1000000..1000120?content-type=text/plain;coord_system_version=GRCz11";
      try{
        const r = await fetch(url, {headers:{Accept:"text/plain"}});
        const t = await r.text();
        return {ok:r.ok, status:r.status, len:t.length, head:t.slice(0,60)};
      }catch(e){ return {error: String(e)}; }
    }""")
    print("cross-origin fetch from a real http origin:", res)
    b.close()
srv.shutdown()

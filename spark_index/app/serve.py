"""Loopback-only read-only search UI. Run from spark-index."""
from http.server import HTTPServer,BaseHTTPRequestHandler
import json
from pathlib import Path
from urllib.parse import parse_qs,urlsplit
from spark_index.app.pilot import Pilot


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def do_GET(self):
        if self.headers.get("Host")!=f"127.0.0.1:{self.server.server_port}":
            self.send_error(403)
            return
        parsed=urlsplit(self.path)
        if parsed.path=="/":
            self.reply("text/html",Path("spark_index/app/static/index.html").read_bytes())
            return
        if parsed.path=="/examples":
            self.reply("application/json",Path("reports/pilot/examples.json").read_bytes())
            return
        if parsed.path!="/search":
            self.send_error(404)
            return
        try:
            params={k:v[-1] for k,v in parse_qs(parsed.query,max_num_fields=10).items()}
            q=params.get("q","").strip()
            repo=params.get("repo","")
            task=params.get("task","find")
            app=self.server.pilot
            if task=="catalog":
                result=dict(keys=sorted([*app.search.catalog,*app.registry.by_key]),
                            repos=sorted(app.search.pins))
            elif not q or len(q)>512:
                raise ValueError("Enter a query of 1-512 characters")
            elif task=="find":
                result=app.lookup(q)
            elif task=="history":
                if not app.intent:
                    raise ValueError("History is unavailable. Run python -m spark_index.knowledge.intent")
                result=app.intent.find(q)
            elif task=="code":
                result=app.reverse(repo,q,int(params["line"]))
            elif task=="tests":
                result=app.ranked(repo,sources=[q])
            elif task=="rank":
                result=app.ranked(repo,q)
            else:
                raise ValueError("unknown task")
            self.reply("application/json",json.dumps(result).encode())
        except (ValueError,KeyError) as exc:
            self.reply("application/json",json.dumps(dict(error=str(exc))).encode(),400)
        except Exception:
            self.reply("application/json",b'{"error":"Index error. Check pinned data and rebuild."}',500)

    def reply(self,content,body,status=200):
        self.send_response(status)
        self.send_header("Content-Type",content+"; charset=utf-8")
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Content-Security-Policy","default-src 'none'; connect-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'")
        self.send_header("Content-Length",str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def serve(port=8765):
    with HTTPServer(("127.0.0.1",port),Handler) as server:
        server.pilot=Pilot()
        print("http://127.0.0.1:"+str(server.server_port),flush=True)
        server.serve_forever()


if __name__=="__main__":
    serve()


"""Project-local, one-round questionnaire receiver. Only 127.0.0.1 is used."""
import argparse
import errno
from http.server import BaseHTTPRequestHandler, HTTPServer
from http.client import HTTPConnection, HTTPException
import json
from pathlib import Path
import secrets
import sys
import time
import webbrowser

from generate import HERE, generate, project_paths
from round_state import (bind, commit, configure, current, form_bytes, read_for_agent,
                         read_ready, target, writer)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def setup(self):
        super().setup()
        self.connection.settimeout(5)

    def send(self, code, data, content_type="application/json; charset=utf-8"):
        body = data if isinstance(data, bytes) else json.dumps(data, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Cache-Control","no-store")
        self.send_header("Referrer-Policy","no-referrer")
        self.send_header("X-Frame-Options","DENY")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Content-Type", content_type)
        if self.headers.get("Origin") == "null":
            self.send_header("Access-Control-Allow-Origin","null")
            self.send_header("Access-Control-Allow-Headers","X-Intake-Key, Content-Type")
            self.send_header("Access-Control-Allow-Methods","POST, OPTIONS")
            self.send_header("Access-Control-Allow-Private-Network","true")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def valid(self):
        return (self.headers.get("Host") == self.server.host and
                self.headers.get("Origin") in (None, "null", "http://" + self.server.host))

    def do_GET(self):
        if self.valid() and self.path == self.server.route:
            return self.send(200, self.server.page, "text/html; charset=utf-8")
        if self.valid() and self.path == self.server.route + "/ping":
            return self.send(200, {"generationId":self.server.generation})
        self.send(404,{})

    def do_OPTIONS(self):
        if not self.valid() or self.path != self.server.route:
            return self.send(403,{})
        self.send(204,b"")

    def do_POST(self):
        s = self.server
        if (not self.valid() or self.path != s.route or
                self.headers.get("X-Intake-Key") != s.key or
                self.headers.get_content_type() != "application/json"):
            return self.send(403,{"error":"请从本轮项目问卷提交。"})
        try:
            size = int(self.headers.get("Content-Length","0"))
            if not 0 < size <= 256000:
                raise ValueError("答卷大小异常，请检查输入。")
            body = json.loads(self.rfile.read(size))
            saved = commit(s.config, s.generation, body)
        except (json.JSONDecodeError,UnicodeError,TypeError,KeyError,RecursionError):
            return self.send(400,{"error":"答卷格式有误，请核对或重新打开本页。"})
        except ValueError as exc:
            return self.send(409,{"error":str(exc)})
        except OSError:
            return self.send(503,{"error":"项目目录未能保存或复核答卷，请检查写入权限后重试。"})
        output = target(s.config, saved)
        if not s.done:
            emit({"status":"submitted","readable":True,"path":str(output),"generationId":s.generation})
            s.done = time.monotonic()
        self.send(200,{"generationId":s.generation,"submittedAt":saved["submittedAt"],
                       "status":"submitted","readable":True,
                       "count":len(saved["answers"]),"path":output.relative_to(s.root).as_posix()})


def emit(data):
    print(json.dumps(data, ensure_ascii=False), flush=True)


def metadata(config, state):
    if not state:
        return {"status":"not_started", "readable":False}
    root = config.parent.parent.parent
    obj = {key:state[key] for key in ("generationId", "status", "readable", "projectId", "version")}
    obj.update(projectRoot=str(root), form=str(config.parent / state["form"]),
               receipt=str(target(config, state)))
    if state["readable"]:
        obj["submittedAt"] = state["submittedAt"]
    else:
        obj["url"] = f'http://127.0.0.1:{state["port"]}/form/{state["generationId"]}'
    return obj


def listening(state):
    client = HTTPConnection("127.0.0.1", state["port"], timeout=1.5)
    try:
        client.request("GET", "/form/" + state["generationId"] + "/ping")
        response = client.getresponse()
        return response.status == 200 and json.loads(response.read(256)) == {
            "generationId":state["generationId"]}
    except (OSError, HTTPException, ValueError):
        return False
    finally:
        client.close()


class FreshReceiver(HTTPServer):
    # A new round must not share an active listener's port.
    allow_reuse_address = False
    allow_reuse_port = False


def new_receiver():
    """Bind atomically within the IANA dynamic range, away from browser-blocked ports."""
    for _ in range(32):
        port = 49152 + secrets.randbelow(16384)
        try:
            return FreshReceiver(("127.0.0.1", port), Handler)
        except OSError as exc:
            if exc.errno not in (errno.EADDRINUSE, errno.EACCES) and getattr(exc, "winerror", None) not in (10048, 10013):
                raise
    raise OSError("本机暂时无法分配问卷端口，未生成新问卷。请检查本机端口限制后重试。")


def start(config, mode, form, show):
    root, forms, _ = project_paths(config)
    with writer(config):
        state = current(config, form)
        if state and mode != "new" and state["readable"]:
            emit(metadata(config, state))
            return
        if mode == "new" and state and not state["readable"]:
            raise ValueError("本轮未提交。请使用 start 继续本轮，未生成重复问卷。")
        fresh = not state or mode == "new"
        if not fresh and listening(state):
            info = metadata(config, state)
            emit(info)
            if show:
                webbrowser.open(info["url"])
            return
        previous = None
        if fresh and state:
            previous, _ = read_ready(config, state["generationId"])
            if previous["version"] != json.loads(config.read_text(encoding="utf-8-sig"))["version"]:
                previous = None
        server = new_receiver() if fresh else HTTPServer(("127.0.0.1", state["port"]), Handler)
        try:
            if fresh:
                path = generate(config, HERE/"form.template.html", forms, receiver={
                    "port":server.server_port, "key":secrets.token_urlsafe(32)
                }, previous=previous)
                state = bind(config, path, path.read_bytes())
            server.page, model = form_bytes(config, state)
            server.root, server.config = root, config
            server.generation = state["generationId"]
            server.key = model["receiver"]["key"]
            server.host = f"127.0.0.1:{server.server_port}"
            server.route = "/form/" + server.generation
            server.timeout, server.done = 1, None
        except BaseException:
            server.server_close()
            raise
    with server:
        info = metadata(config, state)
        emit(info)
        if show:
            webbrowser.open(info["url"])
        # Identical POSTs can be retried after a lost browser response.
        while server.done is None or time.monotonic()-server.done < 30:
            server.handle_request()


def main(argv=None):
    p = argparse.ArgumentParser(description="本项目画像问卷。start 首次生成，再次进入自动续接。")
    p.add_argument("mode",choices=("prepare","start","new","resume","status","wait","read"))
    p.add_argument("form",nargs="?",help="可选，绑定到本轮 HTML 文件名或完整路径")
    p.add_argument("--project",type=Path,help="项目根目录，未指定配置时默认当前目录")
    p.add_argument("--config",type=Path,help="首次创建时使用的证据配置")
    p.add_argument("--open",action="store_true")
    p.add_argument("--timeout",type=int,default=600)
    args = p.parse_args(argv)
    if (args.mode=="new" and args.form) or (args.mode=="resume" and not args.form):
        p.error("new 无需路径，resume 需要本轮问卷路径。")
    config = configure(args.project, args.config, args.mode in ("prepare","start","new"),
                       metadata_only=args.mode in ("status","wait","read"))
    if args.mode == "prepare":
        state = current(config)
        emit(dict(metadata(config, state), config=str(config)))
        return 0
    if config is None:
        emit(metadata(None, None))
        return 0 if args.mode=="status" else 2
    if args.mode in ("start","new","resume"):
        start(config, args.mode, args.form, args.open)
        return 0
    state = current(config,args.form)
    if args.mode=="status" or state is None:
        emit(metadata(config, state))
        return 0 if args.mode=="status" else 2
    generation = state["generationId"]
    end = time.monotonic() + (args.timeout if args.mode=="wait" else 0)
    while True:
        record = read_for_agent(config, generation)
        if record:
            emit(record)
            return 0
        if time.monotonic()>=end:
            emit(metadata(config, state))
            return 2
        time.sleep(.35)


if __name__=="__main__":
    try:
        sys.exit(main())
    except (ValueError,KeyError,TypeError,OSError,RecursionError) as problem:
        print("未完成操作，未输出答卷内容。",problem,file=sys.stderr)
        sys.exit(1)

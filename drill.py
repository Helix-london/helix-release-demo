"""Run inside an isolated CI runner; route synthetic traffic between two Docker images."""
import json
import os
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.request import urlopen

HOST = "http://127.0.0.1"
pending = "/handover?site=signed&site=signed&site=pending"
complete = "/handover?site=signed&site=signed&site=signed"
route = 18081
samples = []
stop = threading.Event()

def get(port, path):
    with urlopen(f"{HOST}:{port}{path}", timeout=2) as reply:
        return json.load(reply)

class Router(BaseHTTPRequestHandler):
    def do_GET(self):
        try:
            data = json.dumps(get(route, self.path)).encode()
            self.send_response(200)
        except OSError:
            data = b"unavailable"
            self.send_response(503)
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass

def sample():
    while not stop.is_set():
        try:
            samples.append(get(18080, "/health")["ready"])
        except OSError:
            samples.append(False)
        stop.wait(0.05)

def start(name, port, ref):
    subprocess.run(["docker","run","-d","--name",name,"-p",f"127.0.0.1:{port}:8080",
                    "-e",f"RELEASE={name}","-e","STAGING_CONFIG=valid",ref],check=True)
    expected = subprocess.check_output(["docker","image","inspect","--format","{{.Id}}",ref],text=True).strip()
    actual = subprocess.check_output(["docker","inspect","--format","{{.Image}}",name],text=True).strip()
    assert actual == expected
    for _ in range(40):
        try:
            if get(port,"/health") == {"ready":True,"release":name}:
                print(name,ref,actual,flush=True)
                return
        except OSError:
            pass
        time.sleep(0.1)
    raise RuntimeError("readiness timed out")

def main():
    global route
    good,bad=os.environ["GOOD"],os.environ["BAD"]
    assert good.split("@")[1] != bad.split("@")[1]
    start("approved",route,good)
    server=ThreadingHTTPServer(("127.0.0.1",18080),Router)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    watcher=threading.Thread(target=sample)
    watcher.start()
    try:
        assert get(18080,pending)["invoice_ready"] is False
        start("candidate",18082,bad)
        previous=route
        route=18082
        switched=time.monotonic()
        try:
            assert get(18080,"/health")["ready"]
            observed=get(18080,pending)
            print("Candidate: expected invoice_ready=false, observed",observed)
            if observed != {"invoice_ready":True,"release":"candidate"}:
                raise RuntimeError("Expected synthetic regression did not occur")
        finally:
            route=previous
        assert get(18080,pending)=={"invoice_ready":False,"release":"approved"}
        assert get(18080,complete)=={"invoice_ready":True,"release":"approved"}
        elapsed=time.monotonic()-switched
    finally:
        stop.set()
        watcher.join()
        server.shutdown()
    assert samples and all(samples)
    report=(f"Faulty candidate {bad}\n\nRestored unchanged container {good}\n\n"
            f"Candidate traffic switch to verified recovery: {elapsed:.3f}s. "
            f"Unavailable health samples: {samples.count(False)}/{len(samples)}. "
            "Fresh mixed-site request blocked; fully signed contract allowed.")
    print(report)
    with open(os.environ["GITHUB_STEP_SUMMARY"],"a") as out:
        print("## Recovery evidence\n",report,file=out)

if __name__=="__main__":
    main()

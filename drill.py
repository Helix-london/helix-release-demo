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
sample_errors = []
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
            data = get(18080, "/health")
            samples.append((data["release"], data["ready"]))
        except OSError:
            samples.append(("unavailable", False))
        except Exception as exc:
            sample_errors.append(str(exc))
            return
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
                return actual
        except OSError:
            pass
        time.sleep(0.1)
    raise RuntimeError("readiness timed out")

def main():
    if not __debug__:
        raise RuntimeError("Release checks require Python assertions")
    global route
    good,bad=os.environ["GOOD"],os.environ["BAD"]
    assert good.split("@")[1] != bad.split("@")[1]
    start("approved",route,good)
    server=ThreadingHTTPServer(("127.0.0.1",18080),Router)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    watcher=threading.Thread(target=sample)
    stable_image_id = None
    elapsed = None
    watcher.start()
    try:
        assert get(18080,pending)["invoice_ready"] is False
        start("candidate",18082,bad)
        def promote(port, name):
            global route
            previous = route
            route = port
            try:
                deadline = time.monotonic() + 3
                while (name, True) not in samples:
                    if time.monotonic() >= deadline:
                        raise RuntimeError("No availability observation for " + name)
                    time.sleep(0.01)
                observed = get(18080, pending)
                print("Expected mixed-site invoice_ready=false; observed", observed)
                if observed != {"invoice_ready": False, "release": name}:
                    raise ValueError("mixed-site contract failed", observed)
                if get(18080, complete) != {"invoice_ready": True, "release": name}:
                    raise ValueError("completed contract failed")
            except Exception:
                route = previous
                raise
        # A healthy candidate stays promoted; the next one must be rejected.
        stable_image_id = start("stable",18083,good)
        promote(18083,"stable")
        assert route == 18083
        switched=time.monotonic()
        try:
            promote(18082,"candidate")
        except ValueError as exc:
            assert exc.args == ("mixed-site contract failed", {"invoice_ready": True, "release": "candidate"})
            assert exc.args[1]["invoice_ready"] is True
        else:
            raise RuntimeError("Expected synthetic regression did not occur")
        assert get(18080,pending)=={"invoice_ready":False,"release":"stable"}
        assert get(18080,complete)=={"invoice_ready":True,"release":"stable"}
        elapsed=time.monotonic()-switched
    finally:
        stop.set()
        watcher.join()
        server.shutdown()
        unavailable = sum(not ready for _, ready in samples)
        detail = [
            f"Candidate image: {bad}",
            f"Stable image: {good}",
            f"Unavailable health samples: {unavailable}/{len(samples)}.",
        ]
        if stable_image_id:
            detail.append(f"Verified container: stable · image ID {stable_image_id}")
        detail.append(f"Candidate ready samples: {samples.count(('candidate', True))}.")
        if sample_errors:
            detail.append("Health sampler error: " + ", ".join(sample_errors))
        if elapsed is None:
            detail.append("Business recovery was not verified. See the failed check in the job log.")
        else:
            detail.extend([
                "Traffic returned to the previous stable container.",
                "Fresh requests confirmed the mixed-site contract was blocked and the fully signed contract was allowed.",
                f"Candidate traffic switch to verified recovery: {elapsed:.3f}s.",
            ])
        report = "\n\n".join(detail)
        print(report)
        if summary_path := os.environ.get("GITHUB_STEP_SUMMARY"):
            with open(summary_path, "a") as out:
                print("## Recovery evidence\n", report, file=out)
    if sample_errors or not samples or unavailable:
        raise RuntimeError("Health sampling failed. See recovery evidence.")

if __name__=="__main__":
    main()

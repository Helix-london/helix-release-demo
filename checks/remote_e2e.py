"""Check actual staging execution for this exact Git revision via GitHub CLI."""
import json
import subprocess

REPO = "Helix-london/helix-release-demo"


def gh(*args):
    return subprocess.check_output(["gh", *args, "-R", REPO], text=True)


if subprocess.run(["git", "diff", "--quiet", "HEAD", "--"]).returncode:
    raise SystemExit("Commit tracked changes or use a clean checkout for exact-revision evidence.")
sha = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
runs = json.loads(gh("run", "list", "--workflow", "release.yml", "--branch", "main",
                     "--commit", sha, "--status", "success", "--limit", "5",
                     "--json", "databaseId,headSha,url"))
for run in runs:
    if run["headSha"] != sha:
        continue
    jobs = json.loads(gh("run", "view", str(run["databaseId"]), "--json", "jobs"))["jobs"]
    if any(job["name"] == "staging" and job["conclusion"] == "success" and
           any("business recovery" in step["name"] and step["conclusion"] == "success"
               for step in job["steps"]) for job in jobs):
        print(f"Verified hosted staging business recovery for {sha}: {run['url']}")
        break
else:
    raise SystemExit(f"No completed passing main staging drill for {sha}. Run or inspect release.yml first.")

#!/usr/bin/env bash
set -euo pipefail
out="${RUNNER_TEMP:?}/helix-security"
mkdir -p "$out"
work=$(mktemp -d)
curl --fail --silent --show-error --location --retry 3 https://github.com/aquasecurity/trivy/releases/download/v0.77.0/trivy_0.77.0_Linux-64bit.tar.gz -o "$work/scanner.tgz"
echo "c9504e6ff8184b91e8e7266c84ad8538f76347f1e5488e07cb083855883cd9a6  $work/scanner.tgz" | sha256sum -c -
tar -C "$work" -xzf "$work/scanner.tgz" trivy
scanner="$work/trivy"
"$scanner" fs --scanners vuln,misconfig,secret --format json -o "$out/build.json" .
for name in approved candidate registry; do
  image=$(docker inspect --format '{{.Image}}' "$name")
  docker image inspect --format '{{json .RepoDigests}}' "$image" > "$out/$name-digests.json"
  "$scanner" image --image-src docker --scanners vuln,secret --format json -o "$out/$name.json" "$image"
done
"$scanner" --version > "$out/scanner.txt"
shellcheck stage.sh checks/scan.sh
python3 - "$out" <<'PY'
import json,sys
from pathlib import Path
out=Path(sys.argv[1])
findings=[]
for target in ('build','approved','candidate','registry'):
    report=json.loads((out/f'{target}.json').read_text())
    for result in report.get('Results',[]):
        for key in ('Vulnerabilities','Misconfigurations','Secrets'):
            for item in result.get(key,[]):
                if item.get('Status','FAIL')!='FAIL':
                    continue
                findings.append([target,item.get('VulnerabilityID',item.get('ID',item.get('RuleID'))),item.get('Severity'),item.get('PkgName'),item.get('FixedVersion')])
(out/'findings.json').write_text(json.dumps(findings,indent=2))
for finding in findings:
    print(*finding)
if findings:
    raise SystemExit(f'{len(findings)} findings require review')
PY

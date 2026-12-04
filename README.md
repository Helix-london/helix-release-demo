# HELIX staging release drill

[Watch the tests and deployment logs](../../actions/workflows/release.yml)

A synthetic handover service unlocks invoicing when every site has signed off. Each push runs three unit tests. A separate GitHub staging job builds the tested revision and serves it in Docker on the runner.

The drill deploys a baseline and a healthy second release. It then deploys the same image with deliberately invalid configuration. The HTTP readiness check returns 503. The release script restores the previous release configuration and makes a fresh handover request to verify that release-2 is serving successfully. A green drill means the failed candidate was rejected and recovery passed.

Staging lasts for the job. This demonstrates configuration rollback with a single image, on synthetic data. Re-run from Actions or locally with Python, Docker, bash, curl and jq:

    python3 -m unittest -v
    docker build -t helix-handover .
    bash stage.sh helix-handover

The local drill uses a disposable container named handover and port 18080. Run on a disposable Docker host.

## Walkthrough: green health check, wrong invoice

Start with [PR 1](https://github.com/Helix-london/helix-release-demo/pull/1) and its [intentionally red check](https://github.com/Helix-london/helix-release-demo/actions/runs/47376633219). Required tests blocked this revision. The corrected rule requires every site to sign.

The current staging drill supersedes the single-image configuration drill above. Run it through Actions on main. On a disposable Linux Docker host with Python 3, GNU sed and unused ports 5000 and 18080–18082, use:

    GITHUB_SHA=$(git rev-parse HEAD) GITHUB_STEP_SUMMARY=/dev/stdout bash stage.sh

1. **Risk.** A customer could be invoiced while one site is still pending. All requests are synthetic and no invoice is issued.
2. **Cause.** A dedicated fixture changes the application rule from all sites to any site. Its image has a distinct registry digest. Readiness still returns 200.
3. **Detection.** Send two signed sites and one pending site through the staging router. Observe the incorrect decision in the log.
4. **Recovery.** Restore the route to the still-running approved container, preserving its original image and configuration. Repeat both mixed-site and fully signed requests. Inspect the Actions job summary for image digests, elapsed drill time and sampled HTTP availability.

The drill deliberately exposes the candidate to synthetic traffic. Availability samples measure reachability, not correctness; recovery timing is local to the runner. In a customer environment, run the same business probe before promotion as well. No production or database rollback is exercised.

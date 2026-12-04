# HELIX staging release drill

[Watch the tests and deployment logs](../../actions/workflows/release.yml)

A synthetic handover service unlocks invoicing when every site has signed off. Each push runs three unit tests. A separate GitHub staging job builds the tested revision and serves it in Docker on the runner.

The drill deploys a baseline and a healthy second release. It then deploys the same image with deliberately invalid configuration. The HTTP readiness check returns 503. The release script restores the previous release configuration and makes a fresh handover request to verify that release-2 is serving successfully. A green drill means the failed candidate was rejected and recovery passed.

Staging lasts for the job. This demonstrates configuration rollback with a single image, on synthetic data. Re-run from Actions or locally with Python, Docker, bash, curl and jq:

    python3 -m unittest -v
    docker build -t helix-handover .
    bash stage.sh helix-handover

The local drill uses a disposable container named handover and port 18080. Run on a disposable Docker host.

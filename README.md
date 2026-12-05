# HELIX release drill

Two of three sites have signed off. Can the customer be invoiced?

The approved service answers **no**. The deliberately faulty candidate answers **yes**, even though its health check passes. This GitHub Actions drill uses synthetic site records to detect the wrong answer, return traffic to the previous stable container and check both invoice outcomes.

[Watch the release workflow](https://github.com/Helix-london/helix-release-demo/actions/workflows/release.yml) · [Inspect the pull request](https://github.com/Helix-london/helix-release-demo/pull/1)

## Verified release
On 4 December 2026, the Desktop Test Agent passed all six suites on commit `e55227d`: CI, unit, integration, end-to-end, performance and security. The staging security scan reported zero findings across the build inputs and three scanned images. The Test Agent independently checked the scan artifact checksum, source revision and image identities. [Inspect the hosted release and security evidence](https://github.com/Helix-london/helix-release-demo/actions/runs/47400250604).

## Follow one release

1. **Start at the pull request.** The first revision allowed a partially signed contract through. The required test failed and blocked the merge. [Open the failing checks](https://github.com/Helix-london/helix-release-demo/actions/runs/47376633219).
2. **Compare the two images.** On main, the staging job builds the approved service and a separate fault fixture. Each has its own registry digest. Staging checks each running image ID and its source revision before sending traffic. The fixture changes the rule from “every site signed” to “any site signed”. [Inspect the build script](stage.sh).
3. **Read the customer response.** Staging routes a request for two signed sites and one pending site to the candidate. The probe requires a JSON boolean and the expected release identity. A healthy candidate that allows the mixed-site invoice triggers rollback. [Inspect the drill](drill.py).
4. **Check recovery.** The router returns traffic to the previous stable container, which is still running the approved image digest. Fresh requests verify both invoice decisions. A partially signed contract must wait. A fully signed contract must be eligible. Open the run summary for the two image digests, elapsed time and number of unavailable health samples.

| Contract submitted | Expected after recovery |
| --- | --- |
| Signed, signed, pending | Invoice blocked |
| Signed, signed, signed | Invoice allowed |

Health samples measure HTTP reachability and reported readiness during the drill. Recovery time runs from the candidate traffic switch to verification of both customer outcomes. All traffic stays on a disposable runner. The service evaluates eligibility using synthetic data and never issues invoices.

## Run it

Open **Actions → HELIX staging release drill → Run workflow** and select **main**. The tests run first. The staging job builds, deploys and exercises the two images.

For the unit tests alone, run `python3 -m unittest -v`. To reproduce staging locally, use a disposable Linux Docker host with Python 3, Bash, GNU sed and ports 5000 and 18080–18083 available.

```bash
GITHUB_SHA=$(git rev-parse HEAD) GITHUB_STEP_SUMMARY=/dev/stdout bash stage.sh
```

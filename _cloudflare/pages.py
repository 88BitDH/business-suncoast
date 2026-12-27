"""Retrieve the successful GitHub-managed Pages artifact for the exact main commit."""
import argparse
import json
import os
import re
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler

REPO = "88BitDH/business-suncoast"
REPO_ID = 1186310747
WORKFLOW = 248483750
ROOT = f"https://api.github.com/repos/{REPO}"
MAX_BYTES = 64 * 1024 * 1024

class DenyRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

class HttpsRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urlsplit(newurl).scheme != "https":
            raise ValueError("Insecure download redirect")
        return super().redirect_request(req, fp, code, msg, headers, newurl)

def gh(path):
    req = Request(ROOT + path, headers={"Accept":"application/vnd.github+json","X-GitHub-Api-Version":"2022-11-28","User-Agent":"Suncoast-release"})
    req.add_unredirected_header("Authorization", "Bearer " + os.environ["GH_TOKEN"])
    try:
        with build_opener(DenyRedirect()).open(req, timeout=30) as response:
            return json.load(response)
    except HTTPError as e:
        raise RuntimeError(f"GitHub metadata request failed (HTTP {e.code})") from None
    except URLError:
        raise RuntimeError("GitHub metadata request failed") from None

def require_main(sha):
    if not re.fullmatch(r"[0-9a-f]{40}", sha):
        raise ValueError("Invalid commit SHA")
    if gh("/git/ref/heads/main")["object"]["sha"] != sha:
        raise RuntimeError("Main changed before release; refusing stale commit")

def candidate(sha, seconds):
    end = time.monotonic() + seconds
    query = urlencode({"branch": "main", "head_sha": sha, "event": "dynamic", "per_page": 10})
    while True:
        require_main(sha)
        runs = gh(f"/actions/workflows/{WORKFLOW}/runs?" + query)["workflow_runs"]
        if runs:
            run = max(runs, key=lambda r: (r["run_number"], r["run_attempt"]))
            if run.get("workflow_id") != WORKFLOW or run.get("path") != "dynamic/pages/pages-build-deployment" or run.get("event") != "dynamic" or run.get("head_branch") != "main" or run.get("head_sha") != sha or run.get("repository",{}).get("id") != REPO_ID or run.get("head_repository",{}).get("id") != REPO_ID:
                raise RuntimeError("Pages workflow identity or provenance mismatch")
            if run.get("status") == "completed":
                if run.get("conclusion") != "success":
                    raise RuntimeError("Latest matching Pages build did not succeed")
                return run
        if time.monotonic() >= end:
            raise RuntimeError("No successful exact-commit Pages build within timeout")
        print("Waiting for GitHub's Pages build...", flush=True)
        time.sleep(20)

def artifact_metadata(run):
    res = gh(f"/actions/runs/{run['id']}/artifacts?name=github-pages&per_page=100")
    artifacts = [a for a in res["artifacts"] if a["name"] == "github-pages" and not a["expired"]]
    if res["total_count"] != 1 or len(artifacts) != 1:
        raise RuntimeError("Expected exactly one unexpired github-pages artifact")
    a = artifacts[0]
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", a.get("digest") or "") or not 0 < a.get("size_in_bytes", 0) <= MAX_BYTES:
        raise RuntimeError("Artifact digest or size missing/invalid")
    return a

def download(artifact, destination):
    import hashlib
    req = Request(ROOT + f"/actions/artifacts/{artifact['id']}/zip")
    req.add_unredirected_header("Authorization", "Bearer " + os.environ["GH_TOKEN"])
    target = None
    try:
        with build_opener(DenyRedirect()).open(req, timeout=30):
            pass
    except HTTPError as e:
        if e.code in (301,302,303,307,308):
            target = e.headers.get("Location")
        else:
            raise RuntimeError(f"Artifact download authorization failed (HTTP {e.code})") from None
    if not target or urlsplit(target).scheme != "https":
        raise RuntimeError("GitHub did not return a secure artifact download URL")
    # Never forward GH_TOKEN to the signed storage URL.
    try:
        with build_opener(HttpsRedirect()).open(Request(target, headers={"Accept-Encoding":"identity"}), timeout=90) as res:
            data = res.read(MAX_BYTES+1)
    except (HTTPError, URLError, TimeoutError):
        raise RuntimeError("Artifact storage download failed") from None
    if len(data) != artifact["size_in_bytes"] or "sha256:" + hashlib.sha256(data).hexdigest() != artifact["digest"]:
        raise RuntimeError("Downloaded artifact size or SHA-256 mismatch")
    destination.write_bytes(data)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--commit", required=True)
    p.add_argument("--wait", type=int, default=480)
    p.add_argument("--archive", type=Path, required=True)
    args=p.parse_args()
    if os.environ.get("GITHUB_REPOSITORY", REPO).lower() != REPO.lower():
        raise RuntimeError("Unexpected release repository")
    run=candidate(args.commit, args.wait)
    artifact=artifact_metadata(run)
    require_main(args.commit)
    download(artifact,args.archive)
    args.archive.with_suffix(".sha256").write_text(artifact["digest"])
    print(f"Verified Pages run {run['id']} artifact {artifact['id']} SHA-256 {artifact['digest']}")

if __name__=="__main__":
    main()

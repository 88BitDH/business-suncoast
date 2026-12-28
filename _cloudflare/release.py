"""Upload a version of the one production static Worker; optionally deploy and smoke-test."""
import argparse
import base64
import hashlib
import json
import mimetypes
import os
import re
import time
import uuid
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, build_opener
from pages import DenyRedirect, require_main
from edge_integrity import verify_asset

WORKER = "suncoast-business-primary-20261227"
ACCOUNT = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "")
PRIMARY = "suncoasttechsupport.com"
ROOT = f"https://api.cloudflare.com/client/v4/accounts/{ACCOUNT}/workers"
SCRIPT = f"/scripts/{WORKER}"
DATE = "2026-12-27"

def uuid_ok(v):
    return isinstance(v,str) and str(uuid.UUID(v))==v

def cf(path, method="GET", data=None, kind="application/json", token=None):
    req=Request(ROOT+path, data=data, method=method, headers={"Accept":"application/json","Content-Type":kind,"User-Agent":"Suncoast-release"})
    req.add_unredirected_header("Authorization", "Bearer "+(token or os.environ["CLOUDFLARE_API_TOKEN"]))
    try:
        with build_opener(DenyRedirect()).open(req, timeout=90) as res:
            envelope=json.load(res)
    except HTTPError as e:
        raise RuntimeError(f"Cloudflare {method} {path} failed (HTTP {e.code})") from None
    except (URLError, TimeoutError):
        raise RuntimeError(f"Cloudflare {method} {path} failed (network)") from None
    if envelope.get("success") is not True:
        codes=[e.get("code") for e in envelope.get("errors",[])]
        raise RuntimeError(f"Cloudflare {method} {path} rejected request; codes {codes}")
    return envelope.get("result")

def post(path, obj):
    return cf(path,"POST",json.dumps(obj,separators=(",",":")).encode())

def multipart(parts):
    boundary="Suncoast"+uuid.uuid4().hex
    body=bytearray()
    for name, filename, ctype, value in parts:
        if not re.fullmatch(r"[A-Za-z0-9_.-]+",name) or (filename is not None and not re.fullmatch(r"[A-Za-z0-9_.-]+",filename)):
            raise ValueError("Invalid multipart field")
        disposition=f'Content-Disposition: form-data; name="{name}"'
        if filename:
            disposition+='; filename="'+filename+'"'
        body.extend(f"--{boundary}\r\n{disposition}\r\nContent-Type: {ctype}\r\n\r\n".encode())
        body.extend(value)
        body.extend(b"\r\n")
    body.extend(f"--{boundary}--\r\n".encode())
    return bytes(body),f"multipart/form-data; boundary={boundary}"

def active():
    ds=cf(SCRIPT+"/deployments")["deployments"]
    if not ds or len(ds[0]["versions"])!=1 or ds[0]["versions"][0]["percentage"]!=100:
        raise RuntimeError("Production is not on one 100% version; refusing automatic deployment")
    v=ds[0]["versions"][0]["version_id"]
    if not uuid_ok(v):
        raise RuntimeError("Unexpected active version ID")
    return v

def upload_version(root,sha,manifest):
    files={}
    for name,meta in manifest.items():
        data=(root/"public"/name[1:]).read_bytes()
        if len(data)!=meta["size"] or hashlib.sha256(data).hexdigest()!=meta["sha256"]:
            raise RuntimeError("Prepared asset changed before upload")
        files[meta["hash"]]=(data,mimetypes.guess_type(name)[0] or "application/octet-stream")
    compact={name:{"hash":m["hash"],"size":m["size"]} for name,m in manifest.items()}
    session=post(SCRIPT+"/assets-upload-session",{"manifest":compact})
    upload_jwt=session["jwt"]
    completion=upload_jwt if not session["buckets"] else None
    for bucket in session["buckets"]:
        parts=[(h,None,files[h][1],base64.b64encode(files[h][0])) for h in bucket]
        body,kind=multipart(parts)
        receipt=cf("/assets/upload?base64=true","POST",body,kind,upload_jwt)
        if receipt and receipt.get("jwt"):
            completion=receipt["jwt"]
    if not completion:
        raise RuntimeError("Cloudflare did not return a completed asset token")
    meta={
        "main_module":"worker.mjs","compatibility_date":DATE,
        "bindings":[{"name":"ASSETS","type":"assets"}],
        "assets":{"jwt":completion,"config":{"html_handling":"none","not_found_handling":"none","run_worker_first":True}},
        "annotations":{"workers/commit_sha":sha,"workers/message":"Suncoast verified GitHub Pages release "+sha[:12]},
    }
    body,kind=multipart([("metadata",None,"application/json",json.dumps(meta).encode()),("worker.mjs","worker.mjs","application/javascript+module",(root/"production-worker.mjs").read_bytes())])
    version=cf(SCRIPT+"/versions","POST",body,kind)
    vid=version.get("id")
    if not uuid_ok(vid):
        raise RuntimeError("Invalid new version response")
    check=cf(SCRIPT+"/versions/"+vid)
    runtime=check["resources"]["script_runtime"]
    ac=runtime.get("assets",{})
    if runtime.get("compatibility_date")!=DATE or ac.get("html_handling")!="none" or ac.get("not_found_handling")!="none" or ac.get("raw_run_worker_first") is not True:
        raise RuntimeError("New Worker version asset routing configuration mismatch")
    bindings=check["resources"]["bindings"]
    if len(bindings)!=1 or bindings[0].get("name")!="ASSETS" or bindings[0].get("type")!="assets":
        raise RuntimeError("New Worker version bindings mismatch")
    print(f"Uploaded and verified staged Worker version {vid}",flush=True)
    return vid

def set_active(vid,message):
    post(SCRIPT+"/deployments",{"strategy":"percentage","versions":[{"version_id":vid,"percentage":100}],"annotations":{"workers/message":message}})

def live_get(path,query,expected_status):
    req=Request("https://"+PRIMARY+path+"?"+query,headers={"Accept-Encoding":"identity","Cache-Control":"no-cache","User-Agent":"Suncoast-release-smoke"})
    try:
        r=build_opener(DenyRedirect()).open(req,timeout=20)
    except HTTPError as e:
        r=e
    except (URLError,TimeoutError):
        raise RuntimeError("Live HTTPS check failed: "+path) from None
    with r:
        if r.code!=expected_status:
            raise RuntimeError(f"Live status mismatch for {path}: {r.code}")
        return r.read(25*1024*1024+1),r.headers

def smoke(root,sha,manifest):
    query="release="+sha[:12]+"-"+uuid.uuid4().hex
    for path,file in [("/","/index.html"),("/index.html","/index.html"),("/services/","/services/index.html"),("/managed-it/","/managed-it/index.html"),("/business-security.html","/business-security.html"),("/robots.txt","/robots.txt"),("/sitemap.xml","/sitemap.xml"),("/assets/site-shell.js","/assets/site-shell.js")]:
        body,h=live_get(path,query,200)
        result=verify_asset(path,file,(root/"public"/file[1:]).read_bytes(),body,manifest[file]["sha256"])
        print(f"Live asset {path}: {result}",flush=True)
        if "noindex" in h.get("X-Robots-Tag","").lower():
            raise RuntimeError("Unexpected preview noindex header: "+path)
    for a,b in [("/it-services","/services/"),("/cybersecurity","/business-security.html"),("/compliance","/wisp-compliance/"),("/contact","/#contact")]:
        _,h=live_get(a,query,302)
        location=urlsplit(h.get("Location",""))
        target=urlsplit("https://"+PRIMARY+b)
        if (location.scheme,location.netloc,location.path,location.fragment,location.query)!=("https",PRIMARY,target.path,target.fragment,query):
            raise RuntimeError("Redirect semantics mismatch: "+a)
    live_get("/tests/business-pricing.test.js",query,404)
    print("Live HTTPS bytes, SEO files, aliases and private-file denial match expected release.",flush=True)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--mode",choices=("stage","release"),required=True)
    p.add_argument("--commit",required=True)
    p.add_argument("--root",type=Path,default=Path(".release"))
    args=p.parse_args()
    if os.environ.get("GITHUB_REPOSITORY","").lower()!="88bitdh/business-suncoast" or os.environ.get("GITHUB_REF")!="refs/heads/main":
        raise RuntimeError("Release must execute from the authorized main branch")
    if not re.fullmatch(r"[0-9a-f]{32}", ACCOUNT) or not os.environ.get("CLOUDFLARE_API_TOKEN"):
        raise RuntimeError("Production account ID and API token must be configured in the protected environment")
    sha=args.commit
    require_main(sha)
    manifest=json.loads((args.root/"manifest.json").read_text())
    if json.loads((args.root/"provenance.json").read_text())["commit"]!=sha:
        raise RuntimeError("Prepared release provenance mismatch")
    old=active()
    vid=upload_version(args.root,sha,manifest)
    if args.mode=="stage":
        if active()!=old:
            raise RuntimeError("Production deployment changed unexpectedly during staging")
        print("Staged only; production version remains "+old)
        return
    require_main(sha)
    if active()!=old:
        raise RuntimeError("Production deployment changed during upload; refusing overwrite")
    print(f"Deploying {vid}; rollback version {old}",flush=True)
    # Deployment requests are not retried blindly: verify whether the new version became active.
    try:
        set_active(vid,"Verified GitHub main release "+sha[:12])
        last=None
        for attempt in range(6):
            try:
                if active()!=vid:
                    raise RuntimeError("New version not yet confirmed active")
                smoke(args.root,sha,manifest)
                return
            except RuntimeError as e:
                last=e
                print(f"Smoke check {attempt+1}/6: {e}",flush=True)
                if attempt<5:
                    time.sleep(10)
        raise RuntimeError("Release smoke checks did not pass") from last
    except Exception:
        if active()==vid:
            print("Smoke/deployment check failed. Restoring previous verified version.",flush=True)
            set_active(old,"Automatic rollback after failed release "+sha[:12])
            if active()!=old:
                raise RuntimeError("Rollback could not be confirmed; operator intervention required")
            print("Rollback confirmed: "+old,flush=True)
        else:
            print("Active version is not this release; do not overwrite another deployment.",flush=True)
        raise

if __name__=="__main__":
    main()

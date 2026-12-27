"""Verify a GitHub Pages artifact, then prepare exactly the public release."""
import argparse
import base64
import hashlib
import io
import json
import re
import tarfile
import zipfile
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urljoin, urlsplit
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parent
PRIMARY = "suncoasttechsupport.com"
MAX_ARCHIVE = 64 * 1024 * 1024
MAX_TOTAL = 64 * 1024 * 1024
MAX_FILE = 25 * 1024 * 1024
ALLOWED_EXT = {".html", ".js", ".css", ".jpg", ".jpeg", ".png", ".webp", ".svg", ".xml", ".txt", ".ico", ".woff", ".woff2"}
LEGACY_IGNORED = {
    "/tests/business-pricing.test.js", "/tests/business-browser-review.cjs",
    "/security/email-reveal/ROLLBACK.html", "/security/email-reveal/ROLLBACK.md",
    "/security/email-reveal/worker.mjs", "/security/email-reveal/release-plan.json",
    "/security/email-reveal/production.test.mjs",
    "/security/email-reveal/fallback-email-reveal.js", "/images/test.txt",
}

def require(ok, why):
    if not ok:
        raise ValueError(why)

def public_path(name):
    if name.startswith("./"):
        name = name[2:]
    require(not name.startswith("/") and "\\" not in name and "\x00" not in name, "Unsafe archive path")
    if name in ("", "."):
        return "/"
    name = name.rstrip("/")
    parts = name.split("/")
    require(all(p not in ("", ".", "..") and not p.startswith(".") for p in parts), "Unsafe archive path")
    require(all(re.fullmatch(r"[A-Za-z0-9_.-]+", p) for p in parts), "Unexpected archive path characters")
    return "/" + "/".join(parts)

def approved_paths():
    entries = json.loads((HERE / "public-files.json").read_text())
    require(isinstance(entries, list) and len(entries) == len(set(entries)), "Duplicate allowlist paths")
    required = {"/index.html", "/robots.txt", "/sitemap.xml", "/services/index.html", "/managed-it/index.html", "/business-security.html", "/wisp-compliance/index.html", "/thank-you.html"}
    require(required.issubset(entries), "Required production paths missing")
    for path in entries:
        require(path == public_path(path[1:]) and path.startswith("/"), "Invalid public path")
        require(PurePosixPath(path).suffix in ALLOWED_EXT and path not in LEGACY_IGNORED, "Disallowed public path")
        require(not path.startswith(("/security/", "/tests/", "/_cloudflare/", "/api/")), "Protected directory in public allowlist")
    return set(entries)

def extract(archive, digest, allowed):
    require(re.fullmatch(r"sha256:[0-9a-f]{64}", digest), "Artifact digest missing or malformed")
    require(archive.stat().st_size <= MAX_ARCHIVE, "ZIP too large")
    data = archive.read_bytes()
    require("sha256:" + hashlib.sha256(data).hexdigest() == digest, "Artifact SHA-256 mismatch")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        require(z.namelist() == ["artifact.tar"], "Expected only artifact.tar in ZIP")
        require(z.getinfo("artifact.tar").file_size <= MAX_TOTAL, "Tar too large")
        tar = z.read("artifact.tar")
    found, ignored, seen, total = {}, set(), set(), 0
    with tarfile.open(fileobj=io.BytesIO(tar), mode="r:") as t:
        for member in t:
            path = public_path(member.name)
            if member.isdir():
                continue
            require(member.isfile(), "Unsupported archive member type")
            require(path not in seen, "Duplicate archive member")
            seen.add(path)
            require(0 <= member.size <= MAX_FILE, "Asset size exceeds policy")
            total += member.size
            require(total <= MAX_TOTAL, "Archive content exceeds policy")
            if path in LEGACY_IGNORED:
                ignored.add(path)
                continue
            # GitHub Pages may copy its custom-domain configuration into the
            # artifact; it is not an HTTP asset for the Cloudflare Worker.
            # Verify the exact expected domain instead of ignoring arbitrary
            # non-allowlisted content.
            require(path in allowed or path == "/CNAME", f"Unreviewed artifact file: {path}; update public-files.json explicitly")
            f = t.extractfile(member)
            require(f is not None, "Could not read archive member")
            content = f.read()
            require(len(content) == member.size, "Archive size mismatch")
            if path == "/CNAME":
                primary = PRIMARY.encode("ascii")
                require(content in (primary, primary + b"\n", primary + b"\r\n"), "Unexpected Pages CNAME domain")
                ignored.add(path)
                continue
            found[path] = content
    require(set(found) == allowed, "Artifact missing approved paths: " + ", ".join(sorted(allowed-set(found))))
    return found, ignored

class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links, self.canon, self.ids = [], [], set()
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get("id"):
            self.ids.add(a["id"])
        if tag == "link" and a.get("rel") == "canonical":
            self.canon.append(a.get("href"))
        for attr in ("href", "src"):
            if a.get(attr):
                self.links.append(a[attr])

def resolve(path, files):
    p = unquote(path)
    if p in files:
        return p
    return p.rstrip("/") + "/index.html"

def validate_site(files):
    html = {}
    for p, body in files.items():
        if p.endswith(".html"):
            source = body.decode("utf-8")
            require("business.suncoasttechsupport.net" not in source, f"Legacy business host in {p}")
            page = Page()
            page.feed(source)
            require(len(page.canon) <= 1, f"Duplicate canonical: {p}")
            for c in page.canon:
                require(c and urlsplit(c).scheme == "https" and urlsplit(c).hostname == PRIMARY, f"Wrong canonical: {p}")
            html[p] = page
    refs = 0
    for p, page in html.items():
        for link in page.links:
            if link.startswith(("tel:", "sms:", "mailto:", "javascript:", "data:", "#", "//")):
                continue
            dest = urlsplit(urljoin("https://" + PRIMARY + p, link))
            if dest.hostname != PRIMARY:
                continue
            refs += 1
            target = resolve(dest.path, files)
            require(target in files, f"Missing internal reference: {p} -> {link}")
            if dest.fragment and target in html:
                require(unquote(dest.fragment) in html[target].ids, f"Missing fragment: {p} -> {link}")
    xml = ET.fromstring(files["/sitemap.xml"])
    require(xml.tag == "{http://www.sitemaps.org/schemas/sitemap/0.9}urlset", "Invalid sitemap root")
    locs = [n.text for n in xml.findall(".//{http://www.sitemaps.org/schemas/sitemap/0.9}loc")]
    require(locs and len(locs) == len(set(locs)), "Empty or duplicated sitemap")
    for loc in locs:
        u = urlsplit(loc)
        target = resolve(u.path, files)
        require(u.scheme == "https" and u.hostname == PRIMARY and target in html and html[target].canon == [loc], "Sitemap target/canonical mismatch: " + str(loc))
    require("Sitemap: https://suncoasttechsupport.com/sitemap.xml" in files["/robots.txt"].decode(), "Wrong sitemap in robots.txt")
    require("Disallow: /\n" not in files["/robots.txt"].decode(), "Production robots blocks entire site")
    require("We reply within one business day." in files["/thank-you.html"].decode(), "Unexpected thank-you wording")
    print(f"Verified {len(html)} HTML pages, {len(locs)} sitemap URLs, {refs} same-host references")

def build(archive, digest, output, commit):
    require(re.fullmatch(r"[0-9a-f]{40}", commit), "Invalid Git SHA")
    require(not output.exists(), "Output directory already exists; use a new directory")
    files, ignored = extract(archive, digest, approved_paths())
    validate_site(files)
    manifest, payloads = {}, {}
    for name, data in sorted(files.items()):
        # Keep precisely the hash scheme used for the initial live Cloudflare asset bundle.
        digest32 = hashlib.sha256(base64.b64encode(data) + PurePosixPath(name).suffix[1:].encode()).hexdigest()[:32]
        require(digest32 not in payloads or payloads[digest32] == data, "Asset hash collision")
        payloads[digest32] = data
        manifest[name] = {"hash": digest32, "size": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    output.mkdir()
    for name, data in files.items():
        path = output / "public" / name[1:]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    template = (HERE / "worker.template.mjs").read_text()
    require(template.count("__PUBLIC_FILES_JSON__") == 1, "Invalid Worker template")
    (output / "production-worker.mjs").write_text(template.replace("__PUBLIC_FILES_JSON__", json.dumps(sorted(files), separators=(",", ":"))))
    (output / "manifest.json").write_text(json.dumps(manifest, sort_keys=True))
    (output / "provenance.json").write_text(json.dumps({"commit": commit, "artifact_digest": digest, "files": len(files), "legacy_excluded": sorted(ignored)}, indent=2))
    print(f"Prepared {len(files)} allowlisted files. Excluded {len(ignored)} known non-public configuration or legacy files.")

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--archive", type=Path, required=True)
    p.add_argument("--digest", required=True)
    p.add_argument("--commit", required=True)
    p.add_argument("--output", type=Path, default=Path(".release"))
    args = p.parse_args()
    build(args.archive, args.digest, args.output, args.commit)

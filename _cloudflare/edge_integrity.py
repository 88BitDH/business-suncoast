"""Fail-closed recognition of the single observed Cloudflare JSD HTML insertion.

The security script remains in the live response; only the comparison ignores
a byte-exact, narrowly recognized provider wrapper. Never execute it or
change Cloudflare security. Template verified by read-only PR #7, run #8
(2026-12-28). If Cloudflare changes it, stop and review fresh evidence.
"""
import base64
import hashlib
import re

# Request-specific values are placeholders, not captured real values.
_JSD_TEMPLATE = "<script>(function(){function c(){var b=a.contentDocument||(a.contentWindow&&a.contentWindow.document);if(b){var d=b.createElement('script');d.innerHTML=\"window.__CF$cv$params={r:'<RAY>',t:'<TIME>'};var l=window.parent.location,o;try{o=new URL(l.origin).origin}catch(e){try{o=new URL(new URL(l.href).origin).origin}catch(e){o=''}}var u='/cdn-cgi/challenge-platform/scripts/jsd/main.js?ray=<RAY>',a=document.createElement('script');a.src=o?new URL(u,o).href:u;document.getElementsByTagName('head')[0].appendChild(a);\";b.getElementsByTagName('head')[0].appendChild(d)}}if(document.body){var a=document.createElement('iframe');a.height=1;a.width=1;a.style.position='absolute';a.style.top=0;a.style.left=0;a.style.border='none';a.style.visibility='hidden';document.body.appendChild(a);if('loading'!==document.readyState)c();else if(window.addEventListener)document.addEventListener('DOMContentLoaded',c);else{var e=document.onreadystatechange||function(){};document.onreadystatechange=function(b){e(b);'loading'!==document.readyState&&(document.onreadystatechange=e,c())}}}})();</script>".encode("ascii")
_JSD_PATTERN = re.compile(
    re.escape(_JSD_TEMPLATE)
    .replace(re.escape(b"<RAY>"), rb"(?P<ray>[a-f0-9]{16})", 1)
    .replace(re.escape(b"<TIME>"), rb"(?P<time>[A-Za-z0-9+/]{12,48}={0,2})", 1)
    .replace(re.escape(b"<RAY>"), rb"(?P=ray)", 1)
)

def match_jsd_insertion(expected, actual):
    """Accept exactly one known JSD script immediately before the closing body."""
    offset = expected.rfind(b"</body>")
    delta = len(actual) - len(expected)
    if offset < 0 or not 1 <= delta <= 2500:
        return False
    if actual[:offset] != expected[:offset] or actual[offset+delta:] != expected[offset:]:
        return False
    match = _JSD_PATTERN.fullmatch(actual[offset:offset+delta])
    if not match:
        return False
    # Restrict the time value to a valid, canonical base64 encoding, not JS.
    try:
        encoded = match["time"]
        decoded = base64.b64decode(encoded, validate=True)
        return base64.b64encode(decoded) == encoded
    except ValueError:
        return False

def verify_asset(path, file, expected, actual, expected_sha):
    """Verify the prepared asset's digest and the actual bytes, fail closed."""
    if hashlib.sha256(expected).hexdigest() != expected_sha:
        raise RuntimeError("Prepared asset hash mismatch: " + file)
    if actual == expected:
        return "exact"
    if file.endswith(".html") and match_jsd_insertion(expected, actual):
        return "verified Cloudflare JSD insertion only"
    raise RuntimeError(
        f"Live asset hash mismatch: {path} "
        f"(expected {expected_sha}, actual {hashlib.sha256(actual).hexdigest()}; "
        f"expected size {len(expected)}, actual size {len(actual)})"
    )

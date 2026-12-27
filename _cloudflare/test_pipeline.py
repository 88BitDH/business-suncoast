import hashlib
import io
import json
import os
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch
import prepare
import pages
import release

ROOT=Path(os.environ.get("SUNCOAST_FIXTURE_ROOT",Path(__file__).resolve().parent.parent))
SHA="a"*40
OLD="11111111-1111-4111-8111-111111111111"
NEW="22222222-2222-4222-8222-222222222222"
def fixture():
    files={}
    for p in prepare.approved_paths():
        source=ROOT/p[1:]
        # Pages generates this CSS from the Jekyll theme; it is not in the
        # raw checkout. Unit tests use synthetic CSS only for that generated
        # path. The main validation job checks actual built bytes separately.
        if p == "/assets/css/style.css" and not source.exists():
            files[p]=b"/* synthetic generated Pages CSS for archive unit tests */\n"
        else:
            files[p]=source.read_bytes()
    return files
def archive(directory, files, extra=(), duplicate=None):
    tar=io.BytesIO()
    with tarfile.open(fileobj=tar,mode="w") as t:
        for p,b in files.items():
            m=tarfile.TarInfo("."+p);m.size=len(b);t.addfile(m,io.BytesIO(b))
        for m,b in extra:
            t.addfile(m,io.BytesIO(b) if b is not None else None)
        if duplicate:
            b=files[duplicate];m=tarfile.TarInfo("."+duplicate);m.size=len(b);t.addfile(m,io.BytesIO(b))
    path=Path(directory)/"pages.zip"
    with zipfile.ZipFile(path,"w",zipfile.ZIP_DEFLATED) as z:z.writestr("artifact.tar",tar.getvalue())
    return path,"sha256:"+hashlib.sha256(path.read_bytes()).hexdigest()

class ArtifactTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.files=fixture()
    def test_success_with_known_legacy_exclusions(self):
        f=self.files|{"/images/test.txt":b"excluded"}
        p,d=archive(self.tmp.name,f)
        out=Path(self.tmp.name)/"out"
        prepare.build(p,d,out,SHA)
        self.assertFalse((out/"public/images/test.txt").exists())
        self.assertEqual(set(json.loads((out/"manifest.json").read_text())),set(self.files))
        self.assertEqual((out/"public/index.html").read_bytes(),self.files["/index.html"])
    def test_pages_cname_validated_and_not_published(self):
        p,d=archive(self.tmp.name,self.files|{"/CNAME":b"suncoasttechsupport.com"})
        out=Path(self.tmp.name)/"out"
        prepare.build(p,d,out,SHA)
        self.assertFalse((out/"public/CNAME").exists())
        self.assertIn("/CNAME",json.loads((out/"provenance.json").read_text())["legacy_excluded"])
        self.assertEqual(set(json.loads((out/"manifest.json").read_text())),set(self.files))
    def test_wrong_pages_cname_rejected(self):
        p,d=archive(self.tmp.name,self.files|{"/CNAME":b"business.suncoasttechsupport.net"})
        with self.assertRaisesRegex(ValueError,"Unexpected Pages CNAME domain"):
            prepare.extract(p,d,prepare.approved_paths())
    def test_bad_digest(self):
        p,d=archive(self.tmp.name,self.files)
        with self.assertRaisesRegex(ValueError,"SHA-256"):
            prepare.extract(p,"sha256:"+"0"*64,prepare.approved_paths())
    def test_unreviewed_file(self):
        p,d=archive(self.tmp.name,self.files|{"/assets/unreviewed.js":b"new"})
        with self.assertRaisesRegex(ValueError,"Unreviewed"):
            prepare.extract(p,d,prepare.approved_paths())
    def test_missing_file(self):
        self.files.pop("/index.html");p,d=archive(self.tmp.name,self.files)
        with self.assertRaisesRegex(ValueError,"missing approved"):
            prepare.extract(p,d,prepare.approved_paths())
    def test_path_traversal(self):
        m=tarfile.TarInfo("./../unsafe");m.size=1
        p,d=archive(self.tmp.name,self.files,[(m,b"x")])
        with self.assertRaisesRegex(ValueError,"Unsafe"):
            prepare.extract(p,d,prepare.approved_paths())
    def test_link_member(self):
        m=tarfile.TarInfo("./danger");m.type=tarfile.SYMTYPE;m.linkname="/etc/passwd"
        p,d=archive(self.tmp.name,self.files,[(m,None)])
        with self.assertRaisesRegex(ValueError,"Unsupported"):
            prepare.extract(p,d,prepare.approved_paths())
    def test_duplicate_file(self):
        p,d=archive(self.tmp.name,self.files,duplicate="/index.html")
        with self.assertRaisesRegex(ValueError,"Duplicate"):
            prepare.extract(p,d,prepare.approved_paths())
    def test_invalid_canonical(self):
        self.files["/index.html"]=self.files["/index.html"].replace(b'rel="canonical" href="https://suncoasttechsupport.com/',b'rel="canonical" href="https://invalid.example/')
        with self.assertRaisesRegex(ValueError,"canonical"):
            prepare.validate_site(self.files)

class ProvenanceTests(unittest.TestCase):
    def test_stale_main_rejected(self):
        with patch.object(pages,"gh",return_value={"object":{"sha":"b"*40}}):
            with self.assertRaisesRegex(RuntimeError,"Main changed"):
                pages.require_main(SHA)
    def test_failed_pages_run_rejected(self):
        run={"workflow_id":pages.WORKFLOW,"path":"dynamic/pages/pages-build-deployment","event":"dynamic","head_branch":"main","head_sha":SHA,"repository":{"id":pages.REPO_ID},"head_repository":{"id":pages.REPO_ID},"status":"completed","conclusion":"failure","run_number":1,"run_attempt":1}
        with patch.object(pages,"require_main"),patch.object(pages,"gh",return_value={"workflow_runs":[run]}):
            with self.assertRaisesRegex(RuntimeError,"did not succeed"):
                pages.candidate(SHA,0)
    def test_wrong_workflow_rejected(self):
        run={"workflow_id":999,"run_number":1,"run_attempt":1}
        with patch.object(pages,"require_main"),patch.object(pages,"gh",return_value={"workflow_runs":[run]}):
            with self.assertRaisesRegex(RuntimeError,"provenance mismatch"):
                pages.candidate(SHA,0)
    def test_expired_artifact_rejected(self):
        with patch.object(pages,"gh",return_value={"total_count":1,"artifacts":[{"name":"github-pages","expired":True}]}):
            with self.assertRaisesRegex(RuntimeError,"unexpired"):
                pages.artifact_metadata({"id":123})

class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        (self.root/"manifest.json").write_text("{}")
        (self.root/"provenance.json").write_text(json.dumps({"commit":SHA}))
        self.env=patch.dict(os.environ,{"GITHUB_REPOSITORY":"88BitDH/business-suncoast","GITHUB_REF":"refs/heads/main","CLOUDFLARE_API_TOKEN":"test-only-not-a-real-token"})
        self.env.start();self.addCleanup(self.env.stop)
    def invoke(self,mode,fail=False):
        state=[OLD];changes=[]
        def activate(v,m):state[0]=v;changes.append(v)
        with patch.object(release,"ACCOUNT","a"*32),patch.object(release,"require_main"),patch.object(release,"active",side_effect=lambda:state[0]),patch.object(release,"upload_version",return_value=NEW),patch.object(release,"set_active",side_effect=activate),patch.object(release,"smoke",side_effect=RuntimeError("fake smoke error") if fail else None),patch.object(release.time,"sleep"),patch("sys.argv",["release.py","--mode",mode,"--commit",SHA,"--root",str(self.root)]):
            if fail:
                with self.assertRaisesRegex(RuntimeError,"smoke checks did not pass"):
                    release.main()
            else:
                release.main()
        return changes,state[0]
    def test_stage_never_releases(self):
        self.assertEqual(self.invoke("stage"),([],OLD))
    def test_release_success(self):
        self.assertEqual(self.invoke("release"),([NEW],NEW))
    def test_smoke_failure_rolls_back(self):
        self.assertEqual(self.invoke("release",True),([NEW,OLD],OLD))
    def test_version_upload_never_uses_script_put_or_route_endpoint(self):
        root=self.root; (root/"public").mkdir()
        data=b"example"
        (root/"public/index.html").write_bytes(data)
        (root/"production-worker.mjs").write_text("export default {fetch(){return new Response('test')}}")
        h="a"*32
        manifest={"/index.html":{"hash":h,"size":len(data),"sha256":hashlib.sha256(data).hexdigest()}}
        runtime={"compatibility_date":release.DATE,"assets":{"html_handling":"none","not_found_handling":"none","raw_run_worker_first":True}}
        with patch.object(release,"post",return_value={"jwt":"test-upload-token","buckets":[[h]]}) as post, patch.object(release,"cf",side_effect=[{"jwt":"test-completion-token"},{"id":NEW},{"resources":{"script_runtime":runtime,"bindings":[{"name":"ASSETS","type":"assets"}]}}]) as cf:
            self.assertEqual(release.upload_version(root,SHA,manifest),NEW)
            self.assertEqual(post.call_args.args[0],release.SCRIPT+"/assets-upload-session")
            self.assertEqual(cf.call_args_list[0].args[0],"/assets/upload?base64=true")
            self.assertEqual(cf.call_args_list[1].args[:2],(release.SCRIPT+"/versions","POST"))
            self.assertEqual(cf.call_args_list[2].args[0],release.SCRIPT+"/versions/"+NEW)
    def test_non_main_denied(self):
        with patch.dict(os.environ,{"GITHUB_REF":"refs/heads/untrusted"}),patch("sys.argv",["release.py","--mode","release","--commit",SHA]):
            with self.assertRaisesRegex(RuntimeError,"authorized main"):
                release.main()

if __name__=="__main__":unittest.main()

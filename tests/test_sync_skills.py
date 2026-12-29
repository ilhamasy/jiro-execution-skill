import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("sync", Path(__file__).parents[1] / "skills" / "jiro-execution" / "scripts" / "sync_skills.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

def context(skills):
    return {"project":{"id":"project-a"},"skillsAuthoritative":True,"skillSync":{"mode":"github_latest"},"skills":skills}

class SyncTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.root = Path(self.directory.name)
        self.skill = {"id":"skill-a","name":"Design","sourceUrl":"https://github.com/org/repo"}
        self.version = 1
    def tearDown(self):
        self.directory.cleanup()
    def load(self, source):
        return {"sourceUrl":source,"resolvedCommit":str(self.version)*40,"entrypoint":"SKILL.md"},{"SKILL.md":f"Version {self.version}".encode(),"references/guide.md":b"Guide"}
    def sync(self, execution, skills=None, loader=None):
        return module.sync(self.root,context([self.skill] if skills is None else skills),execution,loader or self.load)
    def test_add_update_remove_preserves_running_snapshot_and_manual_skills(self):
        manual=self.root/".agents/skills/manual/SKILL.md"
        manual.parent.mkdir(parents=True);manual.write_text("Manual")
        first=self.sync("exec-1")
        self.version=2
        second=self.sync("exec-2")
        self.assertEqual((first/"skill-a/SKILL.md").read_text(),"Version 1")
        self.assertEqual((second/"skill-a/SKILL.md").read_text(),"Version 2")
        third=self.sync("exec-3",[])
        self.assertFalse((third/"skill-a").exists())
        state=json.loads((third.parent.parent/"current.json").read_text())
        self.assertEqual(state["skills"],[])
        self.assertFalse((third.parent.parent/state["generation"]/"skill-a").exists())
        self.assertEqual(manual.read_text(),"Manual")
        self.assertEqual((first/"skill-a/SKILL.md").read_text(),"Version 1")
    def test_failure_does_not_remove_current(self):
        first=self.sync("exec-1")
        pointer=first.parent.parent/"current.json"
        before=pointer.read_bytes()
        def fail(_): raise ValueError("Unavailable")
        with self.assertRaisesRegex(ValueError,"Unavailable"):
            self.sync("exec-2",loader=fail)
        self.assertEqual(pointer.read_bytes(),before)
        self.assertFalse((first.parent/"exec-2").exists())
    def test_rejects_incomplete_manifest_and_duplicate_ids(self):
        with self.assertRaises(ValueError): module.sync(self.root,{"project":{"id":"project-a"},"skills":[]},"exec-1",self.load)
        with self.assertRaises(ValueError): self.sync("exec-2",[self.skill,self.skill])
    def test_rejects_unsafe_paths_and_symlinks(self):
        def unsafe(source): return {},{"../outside":b"bad"}
        with self.assertRaises(ValueError): self.sync("exec-1",loader=unsafe)
        self.assertFalse((self.root/"outside").exists())
        (self.root/".jiro/skills/project-a/executions").rmdir()
        (self.root/".jiro/skills/project-a/executions").symlink_to(self.root,target_is_directory=True)
        with self.assertRaises(ValueError): self.sync("exec-2")
    def test_same_execution_cannot_mutate_snapshot(self):
        self.sync("exec-1")
        with self.assertRaisesRegex(ValueError,"already exists"): self.sync("exec-1",[])
    def test_resolves_once_and_downloads_all_files_at_one_commit(self):
        urls=[]
        sha="a"*40
        def get(url):
            urls.append(url)
            if url.endswith("/repos/org/repo"): return b'{"default_branch":"main"}'
            if "/commits/" in url: return json.dumps({"sha":sha}).encode()
            if "/git/trees/" in url: return json.dumps({"tree":[{"path":"SKILL.md","mode":"100644","type":"blob","size":3},{"path":"ref/a.md","mode":"100644","type":"blob","size":3},{"path":"link","mode":"120000","type":"blob","size":3}]}).encode()
            return b"abc"
        metadata,files=module.download(self.skill["sourceUrl"],get)
        self.assertEqual(metadata["resolvedCommit"],sha)
        self.assertEqual(set(files),{"SKILL.md","ref/a.md"})
        self.assertEqual(sum("/commits/" in url for url in urls),1)
        self.assertTrue(all(sha in url for url in urls if "raw.githubusercontent.com" in url))
    def test_download_rejects_non_github_and_ambiguous_repository(self):
        with self.assertRaises(ValueError): module.download("https://example.com/skill")
        def get(url):
            if "/commits/" in url: return json.dumps({"sha":"a"*40}).encode()
            if "/git/trees/" in url: return json.dumps({"tree":[{"path":f"{p}/SKILL.md","mode":"100644","type":"blob","size":1} for p in ("a","b")]}).encode()
            return b'{"default_branch":"main"}'
        with self.assertRaisesRegex(ValueError,"multiple skills"):module.download(self.skill["sourceUrl"],get)

if __name__ == "__main__": unittest.main()

#!/usr/bin/env python3
"""Sync an authoritative Jiro URL manifest into isolated task snapshots (Python 3)."""
import argparse
import fcntl
import json
import os
import re
import shutil
import tempfile
import uuid
from pathlib import Path, PurePosixPath
from urllib.parse import quote, unquote, urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler

LIMIT = 3_000_000
MAX_FILES = 100
ID = re.compile(r"^[a-zA-Z0-9_-]{1,100}$")
SHA = re.compile(r"^[0-9a-f]{40}$")
GENERATION = re.compile(r"^generation-[0-9a-f]{32}$")

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise ValueError("GitHub redirects are not permitted")

def fetch(url, limit=LIMIT):
    parsed = urlsplit(url)
    if parsed.scheme != "https" or parsed.netloc not in ("api.github.com", "raw.githubusercontent.com"):
        raise ValueError("Untrusted download origin")
    request = Request(url, headers={"User-Agent": "jiro-skill-sync", "Accept": "application/vnd.github+json"})
    with build_opener(NoRedirect).open(request, timeout=30) as response:
        data = response.read(limit + 1)
        if len(data) > limit:
            raise ValueError("Skill download exceeds size limit")
        return data

def safe_path(value):
    if not value or "\\" in value or any(ord(c) < 32 for c in value):
        raise ValueError("Invalid skill path")
    path = PurePosixPath(value)
    if path.is_absolute() or any(p in ("", ".", "..") for p in value.split("/")):
        raise ValueError("Unsafe skill path")
    return path

def download(source, get=fetch):
    url = urlsplit(source)
    if url.scheme != "https" or url.netloc not in ("github.com", "raw.githubusercontent.com") or url.query or url.fragment:
        raise ValueError("Use a public GitHub repository or Markdown URL")
    parts = [unquote(part) for part in url.path.strip("/").split("/")]
    for part in parts:
        safe_path(part)
    if len(parts) < 2:
        raise ValueError("Repository missing")
    owner, repo = parts[:2]
    repo = repo.removesuffix(".git")
    if not all(re.fullmatch(r"[A-Za-z0-9_.-]+", p) for p in (owner, repo)):
        raise ValueError("Invalid repository")
    api = f"https://api.github.com/repos/{quote(owner)}/{quote(repo)}"
    ref, entry = None, None
    if url.netloc == "github.com" and len(parts) == 2:
        ref = json.loads(get(api))["default_branch"]
    else:
        rest = parts[3:] if url.netloc == "github.com" and parts[2] == "blob" else parts[2:] if url.netloc == "raw.githubusercontent.com" else []
        if len(rest) < 2 or not rest[-1].lower().endswith(".md"):
            raise ValueError("Select a Markdown file URL or repository root")
        ref, entry = rest[0], "/".join(rest[1:])
    # Resolve the moving source once. Every downloaded file uses this same SHA.
    sha = json.loads(get(api + "/commits/" + quote(ref, safe="")))["sha"]
    if not SHA.fullmatch(sha):
        raise ValueError("Invalid resolved commit")
    tree = json.loads(get(api + "/git/trees/" + sha + "?recursive=1"))
    if tree.get("truncated"):
        raise ValueError("Repository tree is incomplete")
    blobs = [item for item in tree["tree"] if item.get("type") == "blob" and item.get("mode") in ("100644", "100755")]
    if entry is None:
        candidates = sorted(item["path"] for item in blobs if PurePosixPath(item["path"]).name == "SKILL.md")
        if "SKILL.md" in candidates:
            entry = "SKILL.md"
        elif len(candidates) == 1:
            entry = candidates[0]
        else:
            raise ValueError("Repository has zero or multiple skills; use the exact SKILL.md URL")
    if not any(item["path"] == entry for item in blobs):
        raise ValueError("Skill entrypoint unavailable")
    folder = str(PurePosixPath(entry).parent)
    prefix = "" if folder == "." else folder + "/"
    selected = [item for item in blobs if item["path"].startswith(prefix)]
    if len(selected) > MAX_FILES or sum(item.get("size", LIMIT + 1) for item in selected) > LIMIT:
        raise ValueError("Skill bundle exceeds 100 files or 3 MB")
    files, size = {}, 0
    for item in selected:
        relative = item["path"][len(prefix):]
        safe_path(relative)
        data = get(f"https://raw.githubusercontent.com/{quote(owner)}/{quote(repo)}/{sha}/" + quote(item["path"], safe="/"))
        size += len(data)
        if size > LIMIT:
            raise ValueError("Skill bundle exceeds 3 MB")
        files[relative] = data
    entry_relative = entry[len(prefix):]
    if len(files[entry_relative]) > 128 * 1024:
        raise ValueError("Skill entrypoint exceeds 128 KB")
    files[entry_relative].decode("utf-8")
    return {"sourceUrl": source, "resolvedCommit": sha, "entrypoint": entry_relative}, files

def ensure_dir(path):
    # Reject pre-existing links at every component; never traverse unmanaged links.
    for component in [*reversed(path.parents), path]:
        if component.is_symlink():
            raise ValueError("Symlink in managed path")
    path.mkdir(parents=True, exist_ok=True)

def atomic_json(path, value):
    if path.is_symlink():
        raise ValueError("Symlink in manifest path")
    temporary = path.with_name(path.name + "." + uuid.uuid4().hex)
    temporary.write_text(json.dumps(value, indent=2) + "\n")
    os.replace(temporary, path)

def sync(workspace, manifest, execution, loader=download):
    context = manifest.get("data", manifest)
    if context.get("skillsAuthoritative") is not True or context.get("skillSync", {}).get("mode") != "github_latest":
        raise ValueError("A fresh complete URL-only jiro_context manifest is required")
    project = context.get("project", {}).get("id", "")
    if not ID.fullmatch(project) or not ID.fullmatch(execution):
        raise ValueError("Invalid project or execution ID")
    skills = context.get("skills")
    if not isinstance(skills, list) or len(skills) > 12:
        raise ValueError("Invalid or incomplete skill list")
    refs = {}
    for skill in skills:
        sid = skill.get("skillId", skill.get("id", ""))
        if not ID.fullmatch(sid) or sid in refs or not isinstance(skill.get("sourceUrl"), str):
            raise ValueError("Invalid skill reference")
        refs[sid] = skill
    workspace = Path(workspace).resolve()
    root = workspace / ".jiro" / "skills" / project
    existed = root.exists()
    ensure_dir(root)
    marker = root / ".jiro-owned"
    if marker.is_symlink() or (existed and (not marker.is_file() or marker.read_text() != project)):
        raise ValueError("Refusing to adopt an unmanaged directory")
    if not existed:
        marker.write_text(project)
    lock = root / ".sync.lock"
    if lock.is_symlink():
        raise ValueError("Unsafe lock path")
    with lock.open("a") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        snapshots = root / "executions"
        ensure_dir(snapshots)
        snapshot = snapshots / execution
        if snapshot.exists() or snapshot.is_symlink():
            raise ValueError("Execution snapshot already exists; use a fresh execution ID")
        pointer = root / "current.json"
        if pointer.is_symlink():
            raise ValueError("Unsafe manifest path")
        previous = json.loads(pointer.read_text()) if pointer.exists() else None
        if previous and not GENERATION.fullmatch(previous.get("generation", "")):
            raise ValueError("Invalid managed generation")
        staging = Path(tempfile.mkdtemp(prefix=".pending-", dir=root))
        generation = "generation-" + uuid.uuid4().hex
        destination = root / generation
        try:
            resolved = []
            for sid, skill in refs.items():
                metadata, files = loader(skill["sourceUrl"])
                target = staging / sid
                target.mkdir()
                for relative, content in files.items():
                    path = target / safe_path(relative)
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(content)
                resolved.append({"id": sid, "name": skill.get("name", sid), **metadata})
            state = {"projectId": project, "executionId": execution, "generation": generation, "skills": resolved}
            (staging / "manifest.json").write_text(json.dumps(state, indent=2))
            # Snapshots are independent: unassigning a skill never mutates running tasks.
            shutil.copytree(staging, snapshot)
            os.replace(staging, destination)
            atomic_json(pointer, state)
            if previous:
                old = root / previous["generation"]
                if old.is_symlink():
                    old.unlink()
                elif old.exists():
                    shutil.rmtree(old)
            return snapshot
        except Exception:
            shutil.rmtree(staging, ignore_errors=True)
            # An incomplete unpublished snapshot must never be used.
            if not destination.exists():
                shutil.rmtree(snapshot, ignore_errors=True)
            raise

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", required=True)
    parser.add_argument("--manifest", required=True, help="Fresh jiro_context JSON with reference URLs verified by jiro_get_skill")
    parser.add_argument("--execution-id", required=True)
    args = parser.parse_args()
    try:
        print(sync(args.workspace, json.loads(Path(args.manifest).read_text()), args.execution_id))
    except Exception as error:
        parser.exit(1, f"Skill sync stopped: {error}\n")

if __name__ == "__main__":
    main()

"""Pin default branch heads and fetch bare, shallow Git data. No checkout or build."""
import argparse
import concurrent.futures
import json
from pathlib import Path
import subprocess
import time

PROJECTS = ["apache/spark", "delta-io/delta", "apache/gluten",
            "facebookincubator/velox", "apache/livy"]
CACHE = Path(".cache")
LOCK = Path("config/pilot/sources.json")


def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


def head(project):
    url = "https://github.com/" + project + ".git"
    ref, rev = git("ls-remote", "--symref", url, "HEAD").splitlines()
    return project.split("/")[-1], dict(url=url, branch=ref.split()[1], sha=rev.split()[0])


def fetch(item,depth=1):
    name, spec = item
    start = time.monotonic()
    path = CACHE / name
    if not path.exists():
        git("init", "--bare", "-q", str(path))
    prefix = ["-C", str(path)]
    if not git(*prefix, "rev-parse", "--is-bare-repository") == "true":
        raise ValueError(path)
    sha = spec["sha"]
    if depth>1 or subprocess.run(["git", *prefix, "cat-file", "-e", sha], stderr=subprocess.DEVNULL).returncode:
        git(*prefix, "fetch", "--quiet", f"--depth={depth}", "--no-tags", spec["url"], sha)
    git(*prefix, "update-ref", "refs/heads/pinned", sha)
    count = len(git(*prefix, "ls-tree", "-r", "--name-only", sha).splitlines())
    print(name, sha, count, "paths", round(time.monotonic()-start, 1), "s", flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--refresh", action="store_true")
    p.add_argument("--history", action="store_true")
    args = p.parse_args()
    CACHE.mkdir(exist_ok=True)
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        if args.refresh or not LOCK.exists():
            pins = dict(pool.map(head, PROJECTS))
            LOCK.write_text(json.dumps(pins, indent=2, sort_keys=True)+"\n")
        list(pool.map(lambda item: fetch(item,401 if args.history else 1), json.loads(LOCK.read_text()).items()))


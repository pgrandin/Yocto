"""Transfer only the objects the operator signed for this board."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

urls = json.loads(os.environ.pop("S3_TRANSFERS"))
cache = Path("build/sstate-cache")


def transfer(method, name, path, optional=False):
    url = urls[method][name]
    if not url.startswith("https://s3.sd.kazer.org/github-artifacts/pgrandin/Yocto/"):
        raise ValueError("Unexpected object store destination")
    arg = "--upload-file" if method == "put" else "--output"
    result = subprocess.run(
        ["curl", "--silent", "--show-error", "--fail", "--retry", "4",
         "--connect-timeout", "20", "--config", "-", arg, str(path),
         "--write-out", "%{http_code}"],
        input=f'url = "{url}"\n', text=True, stdout=subprocess.PIPE,
    )
    if optional and result.stdout == "404":
        return False
    result.check_returncode()
    print(method, name, path.stat().st_size, flush=True)
    return True


def digest(path):
    sha = hashlib.sha256()
    with path.open("rb") as src:
        for data in iter(lambda: src.read(1024 * 1024), b""):
            sha.update(data)
    return sha.hexdigest()


def save(tmp):
    if not cache.is_dir():
        return
    # Stream one part at a time so the checkpoint doesn't double disk usage.
    part = tmp / "part"
    checks = {}
    with subprocess.Popen(["tar", "-C", str(cache), "-cf", "-", "."],
                          stdout=subprocess.PIPE) as tar:
        for i in range(16):
            with part.open("wb") as dest:
                for _ in range(1536):
                    data = tar.stdout.read(1024 * 1024)
                    if not data:
                        break
                    dest.write(data)
            if not part.stat().st_size:
                break
            key = f"part{i}"
            checks[key] = digest(part)
            transfer("put", key, part)
        if tar.stdout.read(1):
            tar.kill()
            raise RuntimeError("Cache exceeds transfer limit")
        if tar.wait():
            raise RuntimeError("Cache archive failed")
    part.write_text(json.dumps(checks))
    transfer("put", "cache.json", part)


def restore(tmp):
    part = tmp / "part"
    if not transfer("get", "cache.json", part, optional=True):
        print("No previous checkpoint")
        return
    cache.mkdir(parents=True, exist_ok=True)
    with subprocess.Popen(["tar", "-C", str(cache), "-xf", "-"],
                          stdin=subprocess.PIPE) as tar:
        for key, sha in json.loads(part.read_text()).items():
            transfer("get", key, part)
            if digest(part) != sha:
                raise RuntimeError(f"Bad checksum for {key}")
            with part.open("rb") as src:
                shutil.copyfileobj(src, tar.stdin)
        tar.stdin.close()
        if tar.wait():
            raise RuntimeError("Cache extraction failed")


if sys.argv[1] == "publish":
    for key in ("image.wic.bz2", "manifest.txt", "SHA256SUMS"):
        transfer("put", key, Path("out") / key)
else:
    with tempfile.TemporaryDirectory(dir=os.getenv("RUNNER_TEMP")) as folder:
        {"save": save, "restore": restore}[sys.argv[1]](Path(folder))

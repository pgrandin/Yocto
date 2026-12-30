"""Transfer only the objects the operator signed for this board."""
import base64
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zlib

urls = json.loads(zlib.decompress(base64.b64decode(os.environ.pop("S3_TRANSFERS"))))
cache = Path("build/sstate-cache")
size = 64 * 1024 * 1024


def transfer(method, name, path, optional=False):
    url = urls[method][name]
    if not url.startswith("https://s3.sd.kazer.org/github-artifacts/pgrandin/Yocto/"):
        raise ValueError("Unexpected object store destination")
    arg = "--upload-file" if method == "put" else "--output"
    result = subprocess.run(
        ["curl", "--silent", "--show-error", "--fail", "--retry", "5",
         "--connect-timeout", "20", "--max-time", "180", "--config", "-",
         arg, str(path), "--write-out", "%{http_code}"],
        input=f'url = "{url}"\n', text=True, stdout=subprocess.PIPE,
    )
    if optional and result.stdout == "404":
        return False
    result.check_returncode()
    if result.stdout not in ("200", "204"):
        raise RuntimeError(f"{method} {name}: HTTP {result.stdout}")
    print(method, name, path.stat().st_size, flush=True)
    return True


def upload(tmp, src, prefix, index):
    def put(key, data):
        part = tmp / key
        part.write_bytes(data)
        transfer("put", key, part)
        part.unlink()
        return hashlib.sha256(data).hexdigest()

    checks = {}
    with ThreadPoolExecutor(4) as pool:
        futures = {}
        while data := src.read(size):
            key = f"{prefix}{len(futures)}"
            if key not in urls["put"]:
                raise ValueError("Transfer larger than signed object set")
            if len(futures) >= 6:
                futures[f"{prefix}{len(futures)-6}"].result()
            futures[key] = pool.submit(put, key, data)
        checks = {k: f.result() for k, f in futures.items()}
    if not checks:
        raise RuntimeError("Empty archive")
    path = tmp / index
    path.write_text(json.dumps(checks))
    return path


def save(tmp):
    if not cache.is_dir():
        return
    with subprocess.Popen(["tar", "-C", str(cache), "-cf", "-", "."],
                          stdout=subprocess.PIPE) as tar:
        index = upload(tmp, tar.stdout, "part", "cache.json")
        if tar.wait():
            raise RuntimeError("Cache archive failed")
    transfer("put", "cache.json", index)


def restore(tmp):
    index = tmp / "cache.json"
    if not transfer("get", "cache.json", index, optional=True):
        print("No previous checkpoint")
        return
    checks = json.loads(index.read_text())

    def get(i):
        key = f"part{i}"
        path = tmp / key
        transfer("get", key, path)
        if hashlib.sha256(path.read_bytes()).hexdigest() != checks[key]:
            raise RuntimeError(f"Bad checksum for {key}")
        return path

    cache.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(4) as pool, subprocess.Popen(
            ["tar", "-C", str(cache), "-xf", "-"], stdin=subprocess.PIPE) as tar:
        wait = {}
        for i in range(len(checks)):
            for j in range(len(wait), min(i + 6, len(checks))):
                wait[j] = pool.submit(get, j)
            path = wait[i].result()
            with path.open("rb") as src:
                shutil.copyfileobj(src, tar.stdin)
            path.unlink()
        tar.stdin.close()
        if tar.wait():
            raise RuntimeError("Cache extraction failed")


def probe(tmp):
    part = tmp / "probe"
    data = os.urandom(size)
    part.write_bytes(data)
    transfer("put", "probe", part)
    part.unlink()
    transfer("get", "probe", part)
    if part.read_bytes() != data:
        raise RuntimeError("Storage preflight failed")


def publish(tmp):
    with Path("out/image.wic.bz2").open("rb") as src:
        index = upload(tmp, src, "image", "image.json")
    transfer("put", "image.json", index)
    for key in ("manifest.txt", "SHA256SUMS"):
        transfer("put", key, Path("out") / key)


with tempfile.TemporaryDirectory(dir=os.getenv("RUNNER_TEMP")) as folder:
    {"save": save, "restore": restore, "publish": publish,
     "probe": probe}[sys.argv[1]](Path(folder))

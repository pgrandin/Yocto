"""Run only on the operator's machine. No storage account keys go to CI."""
import base64
import json
import subprocess
import sys
import zlib

import botocore.session
from botocore.config import Config

board, prefix, *sources = sys.argv[1:]
source = sources[0] if sources else prefix
if (board not in ("raspberrypi3", "raspberrypi4") or len(sources) > 1
        or not prefix.isalnum() or not source.isalnum()):
    raise SystemExit("Expected a Raspberry Pi target, build ID and optional previous build ID")
s3 = botocore.session.get_session().create_client(
    "s3", endpoint_url="https://s3.sd.kazer.org", region_name="us-east-1",
    config=Config(signature_version="s3v4", s3={"addressing_style": "path"}))
cache = ["cache.json"] + [f"part{i}" for i in range(300)]
outputs = ["manifest.txt", "SHA256SUMS", "image.json"] + [f"image{i}" for i in range(48)]
urls = {}
for verb in ("get", "put"):
    urls[verb] = {}
    for name in ["probe"] + cache + (outputs if verb == "put" else []):
        target = source if verb == "get" and name != "probe" else prefix
        key = f"pgrandin/Yocto/{target}/{board}/{name}"
        urls[verb][name] = s3.generate_presigned_url(
            verb + "_object", Params={"Bucket": "github-artifacts", "Key": key},
            ExpiresIn=604800)
value = base64.b64encode(zlib.compress(json.dumps(urls).encode(), 9))
if len(value) > 48 * 1024:
    raise ValueError("Transfer list exceeds repository secret size")
subprocess.run(["gh", "secret", "set", f"S3_{board.upper()}", "--repo", "pgrandin/Yocto"],
               input=value, check=True)

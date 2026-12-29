"""Run only on the operator's machine. No storage account keys go to CI."""
import json
import subprocess
import sys
import botocore.session
from botocore.config import Config

board, prefix = sys.argv[1:]
if board not in ("raspberrypi3", "raspberrypi4") or not prefix.isalnum():
    raise SystemExit("Expected a Raspberry Pi target and an alphanumeric build ID")
s3 = botocore.session.get_session().create_client(
    "s3", endpoint_url="https://s3.sd.kazer.org", region_name="us-east-1",
    config=Config(signature_version="s3v4", s3={"addressing_style": "path"}))
keys = ["cache.json"] + [f"part{i}" for i in range(16)]
urls = {}
for verb in ("get", "put"):
    urls[verb] = {}
    for name in keys + (["image.wic.bz2", "manifest.txt", "SHA256SUMS"] if verb == "put" else []):
        key = f"pgrandin/Yocto/{prefix}/{board}/{name}"
        urls[verb][name] = s3.generate_presigned_url(
            verb + "_object", Params={"Bucket": "github-artifacts", "Key": key},
            ExpiresIn=604800)
subprocess.run(["gh", "secret", "set", f"S3_{board.upper()}", "--repo", "pgrandin/Yocto"],
               input=json.dumps(urls), text=True, check=True)

#!/usr/bin/env bash
set -euo pipefail
prefix=${1:?Pass the build ID used for signing}
machine=${2:?Pass raspberrypi3 or raspberrypi4}
dest=${3:?Pass the destination directory}
[[ $prefix =~ ^[a-zA-Z0-9]+$ ]]
case "$machine" in
  raspberrypi3) board=RPi3B-plus ;;
  raspberrypi4) board=RPi4 ;;
  *) exit 2 ;;
esac
mkdir -p "$dest"
out="$dest/PowerTune-$board-$prefix"
if [[ -e $out ]]; then
    echo "Already exists: $out" >&2
    exit 1
fi
work=$(mktemp -d "$dest/.powertune-XXXXXXXX")
trap 'rm -rf -- "$work"' EXIT
base="s3://github-artifacts/pgrandin/Yocto/$prefix/$machine"
for file in SHA256SUMS manifest.txt image.json; do
    aws --endpoint-url https://s3.sd.kazer.org s3 cp --only-show-errors "$base/$file" "$work/$file"
done
(
    cd "$work"
    [[ $(wc -l < SHA256SUMS) == 2 ]]
    grep -Eq '^[0-9a-f]{64}  image\.wic\.bz2$' SHA256SUMS
    grep -Eq '^[0-9a-f]{64}  manifest\.txt$' SHA256SUMS
    count=$(python3 -c 'import json; print(len(json.load(open("image.json"))))')
    ((count > 0 && count <= 48))
    for ((i = 0; i < count; i++)); do
        aws --endpoint-url https://s3.sd.kazer.org s3 cp --only-show-errors "$base/image$i" - >> image.wic.bz2
    done
    sha256sum -c SHA256SUMS
    bzip2 -dc image.wic.bz2 | dd of="PowerTune-$board.img" bs=4M conv=sparse status=none
    sfdisk --verify "PowerTune-$board.img"
    sha256sum "PowerTune-$board.img" >> SHA256SUMS
)
mv -T "$work" "$out"
trap - EXIT
printf '%s\n' "$out/PowerTune-$board.img"

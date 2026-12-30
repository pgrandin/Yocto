#!/bin/bash
set -euo pipefail
case "$1" in
  raspberrypi3) dtb=bcm2710-rpi-3-b-plus.dtb; kernel=kernel7.img; gpu=256 ;;
  raspberrypi4) dtb=bcm2711-rpi-4-b.dtb; kernel=kernel7l.img; gpu=1024 ;;
  *) exit 2 ;;
esac
dir="build/tmp/deploy/images/$1"
image="$dir/core-image-base-$1.wic.bz2"
manifest="$dir/core-image-base-$1.manifest"
mkdir -p out
cp "$manifest" out/manifest.txt
for package in powertune powertune-recovery openssl-legacy; do
    grep -E "^$package " "$manifest"
done
if [[ $1 == raspberrypi3 ]]; then
    if grep -q '^rpi-eeprom ' "$manifest"; then exit 1; fi
else
    grep '^rpi-eeprom ' "$manifest"
fi
ln "$(realpath "$image")" out/image.wic.bz2
raw="$RUNNER_TEMP/check.img"
trap 'rm -f "$raw"' EXIT
bzip2 -dc "$image" | dd of="$raw" bs=1M conv=sparse status=none
sfdisk --verify "$raw"
read -r boot root < <(sfdisk --json "$raw" | python3 -c '
import sys, json
t = json.load(sys.stdin)["partitiontable"]
a, b = t["partitions"]
print(a["start"]*t["sectorsize"], b["start"]*t["sectorsize"])')
for f in "$dtb" "$kernel" config.txt cmdline.txt; do
    mdir -i "$raw@@$boot" "::/$f"
done
gpu_config=$(mtype -i "$raw@@$boot" ::/config.txt | tr -d '\r' | grep '^gpu_mem=')
echo "$gpu_config"
test "$gpu_config" = "gpu_mem=$gpu"
test "$(od -An -tx1 -j "$((root+1080))" -N2 "$raw" | tr -d ' ')" = 53ef
(cd out && sha256sum image.wic.bz2 manifest.txt | tee SHA256SUMS)

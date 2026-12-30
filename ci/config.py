"""Derive a locked kas project from PowerTune's Raspberry Pi 4 project."""
from pathlib import Path
import sys
import yaml

revisions = {
    "poky": ("yoctoproject/poky", "445a6223929b9a7a62b575093659e3d9e1aba982"),
    "meta-openembedded": ("openembedded/meta-openembedded", "ce8539c941f6fcbecaca4d16640ac105c0595589"),
    "meta-qt5": ("meta-qt5/meta-qt5", "644ebf220245bdc06e7696ccc90acc97a0dd2566"),
}
machine = sys.argv[1]
if machine not in ("raspberrypi4", "raspberrypi3"):
    raise SystemExit("Expected raspberrypi4 or raspberrypi3")
project = yaml.safe_load(Path("PowerTunePi4.yml").read_text())
project["machine"] = machine
for name, (mirror, rev) in revisions.items():
    project["repos"][name].update(url=f"https://github.com/{mirror}.git", refspec=rev)
conf = project["local_conf_header"]
# Use the Kirkstone override spelling already used in PowerTunePi4_10.yml.
conf["config-options"] = conf["config-options"].replace(
    "KERNEL_MODULE_AUTOLOAD_rpi", "KERNEL_MODULE_AUTOLOAD:rpi"
)
conf["ci"] = """
SRCREV:pn-powertune = "79d363c5eaebfdee7b3ed26fe83710782605ba25"
SRCREV:pn-powertune-recovery = "75507e9500feff166d8adc25f8c708cfc7a94c21"
# PowerTune's second patch implements openat2 for their newer glibc.
# Jammy's tar uses the syscall with directory-relative paths and expects
# Kirkstone pseudo's ENOSYS fallback. Keep this change host-only.
SRC_URI:remove:pn-pseudo-native = "file://0002-openat2-implement-real-behavior-instead-of-ENOSYS-s.patch"
BB_NUMBER_THREADS = "4"
PARALLEL_MAKE = "-j 4"
IMAGE_FSTYPES = "wic.bz2 wic.bmap"
BB_GIT_SHALLOW = "1"
SOURCE_MIRROR_URL = "https://downloads.yoctoproject.org/mirror/sources/"
INHERIT += "own-mirrors"
"""
if machine == "raspberrypi3":
    # The Pi 3 has 1 GiB of shared RAM and no Pi 4 SPI bootloader EEPROM.
    # kas sorts the section names. Replace the Pi 4 allocation at its source
    # so a later config-options assignment cannot undo the Pi 3 setting.
    if conf["config-options"].count('GPU_MEM = "1024"') != 1:
        raise SystemExit("Check upstream GPU memory configuration")
    conf["config-options"] = conf["config-options"].replace(
        'GPU_MEM = "1024"', 'GPU_MEM = "256"'
    )
    conf["ci"] += 'IMAGE_INSTALL:remove = "rpi-eeprom"\n'
Path("powertune-ci.yml").write_text(yaml.safe_dump(project, sort_keys=False))

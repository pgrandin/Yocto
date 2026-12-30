# PowerTune for Raspberry Pi 3B+ and Raspberry Pi 4

This fork builds two SD images using PowerTune Digital's Yocto layer and the
Kirkstone versions of Poky, OpenEmbedded and Qt 5. The base revision is
https://github.com/PowerTuneDigital/Yocto/tree/c8420a27acebdc6521a03edf23c258046422fcc7
and the application is PowerTune 1.99u at
https://github.com/PowerTuneDigital/PowerTuneDigitalOfficial/commit/79d363c5eaebfdee7b3ed26fe83710782605ba25.

| Board | Yocto machine | Boot files | Changes from the Pi 4 project |
| --- | --- | --- | --- |
| Pi 4 | `raspberrypi4` | `kernel7l.img`, `bcm2711-rpi-4-b.dtb` | Uses the upstream hardware settings |
| Pi 3B+ | `raspberrypi3` | `kernel7.img`, `bcm2710-rpi-3-b-plus.dtb` | Uses 256 MiB of GPU memory and excludes the Pi 4 EEPROM package |

**Before booting a Pi 4**, be aware that the upstream first-boot service can stage
a bootloader EEPROM update and reboot the board after 60 seconds. This change
can persist when you swap SD cards. Both images retain the upstream SSH and
debug settings. Use an isolated bench network. The root partition alone is
15,360 MiB. Use a 32 GB or larger card.

These are independent builds. The Pi 3B+ adaptation requires hardware testing.
The ECU daemons are proprietary and a working installation may require vendor
activation. The workflow leaves the images and shared state in private storage.

## Build and retrieve an image

1. Check out this fork's `powertune` branch. The generator in `ci/config.py`
   reads `PowerTunePi4.yml`, fixes the Kirkstone module override syntax and
   pins the layer, application and recovery revisions. For Ubuntu 22.04
   it keeps Kirkstone's fallback for `openat2` in the host packaging tool
   `pseudo-native`. This adjustment only affects the build host.
2. From a trusted machine with GitHub CLI and access to the private
   `github-artifacts` bucket, set a fresh alphanumeric build ID for each
   dispatch. Reusing an ID can overwrite existing files. Pass the previous
   ID as an optional final argument to each signing command to restore a
   previous checkpoint. The signing script uses Python
   `botocore` to grant seven-day access to individual objects under
   `pgrandin/Yocto/<build ID>/<machine>/` at https://s3.sd.kazer.org.
   Never put the signed URLs or storage account keys into the repository.
3. Sign both targets, then dispatch the manual workflow. Wait for both jobs
   to finish before changing the build ID.

```bash
id="pt199u$(date -u +%Y%m%d%H%M%S)"
echo "$id"
python3 ci/sign.py raspberrypi4 "$id"
python3 ci/sign.py raspberrypi3 "$id"
gh workflow run powertune.yml --repo pgrandin/Yocto --ref powertune -f board=both
```

Follow the jobs at https://github.com/pgrandin/Yocto/actions/workflows/powertune.yml.
The workflow runs only on GitHub-hosted Ubuntu runners. It checks the package
manifest, boot files, partition table and ext4 signature before uploading.
The preflight checks a 64 MiB part in both directions.
The compile step stops after 290 minutes to leave time to save Yocto's
shared state within the runner's six-hour limit. For a cold build you may
need several runs. If the checkpoint step succeeded, resume a single board
as follows. Keep the ID of each successful build for the download step.

```bash
previous="$id"
id="pt199u$(date -u +%Y%m%d%H%M%S)"
echo "$id"
board=raspberrypi3  # or raspberrypi4
python3 ci/sign.py "$board" "$id" "$previous"
gh workflow run powertune.yml --repo pgrandin/Yocto --ref powertune -f board="$board"
```

After a successful run, retrieve each image with the AWS CLI, bzip2 and
util-linux installed. Choose a destination on a volume with room for both
raw images. The script checks the compressed files and records a checksum
for each extracted image. It never writes to an SD card.

```bash
bash ci/fetch.sh "$id" raspberrypi4 "$HOME/Downloads/PowerTune"
bash ci/fetch.sh "$id" raspberrypi3 "$HOME/Downloads/PowerTune"
```

## Upstream layer documentation

# meta-raspberrypi

Yocto BSP layer for the Raspberry Pi boards - <http://www.raspberrypi.org/>.

[![Documentation Status](https://readthedocs.org/projects/meta-raspberrypi/badge/?version=latest)](https://meta-raspberrypi.readthedocs.io/en/latest/?badge=latest)
[![Matrix](https://img.shields.io/badge/chat-meta--raspberrypi-brightgreen)](https://matrix.to/#/#meta-raspberrypi:matrix.org)

|                           |                                        |
|:-:                        | :-:                                    |
| Build server sponsored by | [balena.io](https://www.balena.io/) |

## Quick links

* Git repository web frontend:
  <https://github.com/agherzan/meta-raspberrypi>
* Mailing list (yocto mailing list): <yocto@lists.yoctoproject.org>
* Issues management (Github Issues):
  <https://github.com/agherzan/meta-raspberrypi/issues>
* Documentation: <http://meta-raspberrypi.readthedocs.io/en/latest/>

## Description

This is the general hardware specific BSP overlay for the RaspberryPi device.

More information can be found at: <http://www.raspberrypi.org/> (Official Site)

The core BSP part of meta-raspberrypi should work with different
OpenEmbedded/Yocto distributions and layer stacks, such as:

* Distro-less (only with OE-Core).
* Yoe Disto (Video and Camera Products).
* Yocto/Poky (main focus of testing).

## Dependencies

This layer depends on:

* URI: git://git.yoctoproject.org/poky
  * branch: master
  * revision: HEAD

## Quick Start

1. source poky/oe-init-build-env rpi-build
2. Add this layer to bblayers.conf and the dependencies above
3. Set MACHINE in local.conf to one of the supported boards
4. bitbake core-image-base
5. Use bmaptool to copy the generated .wic.bz2 file to the SD card
6. Boot your RPI

## Quick Start with kas

1. Install kas build tool from PyPi (sudo pip3 install kas)
2. kas build meta-raspberrypi/kas-poky-rpi.yml
3. Use bmaptool to copy the generated .wic.bz2 file to the SD card
4. Boot your RPI

To adjust the build configuration with specific options (I2C, SPI, ...), simply add
a section as follows:

```
local_conf_header:
  rpi-specific: |
    ENABLE_I2C = "1"
    RPI_EXTRA_CONFIG = "dtoverlay=pi3-disable-bt"
```

To configure the machine, you have to update the `machine` variable.
And the same for the `distro`.

For further information, you can read more at <https://kas.readthedocs.io/en/latest/index.html>

## Contributing

You can send patches using the GitHub pull request process or/and through the
Yocto mailing list. Refer to the
[documentation](https://meta-raspberrypi.readthedocs.io/en/latest/contributing.html)
for more information.

## Maintainers

* Andrei Gherzan `<andrei at gherzan.com>`

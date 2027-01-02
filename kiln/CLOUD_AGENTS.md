# Kiln instructions for cloud agents

Work on the `kiln` branch, or on a separate working branch created from it if your assignment says so. Never push to or change `master` or any other existing branch without explicit authorization, never force-push, and never rewrite history that is already on the remote.

The current Kiln application is `examples/user/kiln.cud`. `kiln/README.md`, `kiln/ROADMAP.md`, `kiln/MEASUREMENTS.md`, the `.patch` files, and the top-level `kiln/*.py` scripts contain historical material; the OS changes needed by Kiln are already in this branch, so do not apply the old patches or rerun the old patch scripts.

## Rules

- **Language:** write Kiln and any changes to Incudela itself only in Cuditor (`.cud` / `.cudi`). The existing Python and shell host scripts are only for building and testing.
- **Unsafe operations:** Kiln must stay within **714 unsafe ops**. The Stage 42 baseline is 711. `build/cudseal` prints the count, and `kiln/build-cloud.sh` fails if it exceeds 714. Sealing also requires the counts to match `tests/unsafe/baseline.txt`.
- **QEMU processes:** stop only the exact QEMU PIDs that your own scripts started. Never kill QEMU across the machine, and never use `pkill`, `killall`, or pattern-based kills. Other agents may be running their own emulators. The drivers use `kiln/run/qemu_cleanup.py` to stop their QEMU instances in `finally` and `atexit` handlers, and log PIDs to `kiln/s42-qemu-pids.log`. Run only one test suite at a time in a checkout because the tests share disks and temporary files.

## Baseline

Stage 42: full `autotest.py` **249/249 passed**, and `verify_restore.py 10` **10/10 passed**. The full autotest took about 22.4 minutes.

A fresh Ubuntu 24.04 cloud VM without KVM reproduced that result after `kiln/setup-cloud.sh`: clean-clone build sealed Kiln at 711 unsafe ops, autotest **249/249** in 1466 seconds, and `verify_restore.py 10` **10/10**.

## Requirements

Use Linux x86_64; the checked-in bootstrap compiler binaries in `seed/` are Linux x86_64 executables.

- Build: `bash`, coreutils, `cmp`, `sed`, Python 3, GRUB (`grub-mkrescue`, `grub-file`), xorriso, mtools.
- Tests: `qemu-system-x86_64` **10.2.3 or newer**, Python 3 with Pillow and NumPy, and Blender. Stage 42 used Blender 4.5.18. Blender is required by the Suzanne and rendering checks in the autotest and is not stored in this repository. `kiln/run/seqboots.sh` also uses `rg`.

On a fresh Ubuntu 24.04 cloud VM, run:

```sh
bash kiln/setup-cloud.sh
```

That script installs the distro packages, puts Blender 4.5.18 on `PATH` as `blender`, and builds QEMU 10.2.4 into `/usr/local` when the host QEMU is older than 10.2.3. Ubuntu 24.04's `qemu-system-x86` 8.2.2 creates NVMe completion queues before the guest enables MSI-X and then never delivers the I/O interrupt, so Kiln hangs on the first NVMe read. QEMU 10.2.3 fixed that (`hw/nvme: fix admin cq msix setup`).

`download.blender.org` may answer with a Cloudflare 403 from a cloud VM. `kiln/setup-cloud.sh` falls back to public Blender mirrors and checks the published SHA256.

KVM is optional. Kiln's test drivers start QEMU without `-enable-kvm`, so they use TCG when `/dev/kvm` is absent. Nested virtualization is not required.

Manual package install, if you already have a suitable QEMU and Blender:

```sh
sudo apt-get update
sudo apt-get install -y grub-pc-bin grub-efi-amd64-bin xorriso mtools qemu-system-x86 python3-pil python3-numpy ripgrep
```

Put Blender 4.5 on `PATH` as `blender`, or set `KILN_BLENDER=/path/to/blender`. A newer `blender` already on the image is not a substitute for the 4.5 comparison checks.

Optional legacy Linux-compatibility components are built only if the BusyBox source tarball exists in `BB_SRC` (default `/workspace/bb`). They are not needed to build or test Kiln.

## Paths

The scripts locate the repository from their own location, so they work wherever the repository is cloned.

- `KILN_REPO`: override the repository root.
- `KILN_HOME`: override the Kiln working directory (default: the repository's `kiln/`). If set, this directory must contain the runtime layout used by the scripts, including the `run/` directory; leaving it unset is recommended.
- `KILN_BLENDER`: override the Blender executable.

## Build from a fresh clone

```sh
git clone --branch kiln https://github.com/kylecurtis477-lab/incudela.git
cd incudela
bash kiln/setup-cloud.sh
bash kiln/build-cloud.sh
```

This runs `./build.sh` to bootstrap the Cuditor compiler, assembler, and linker from `seed/`; runs `sh examples/efi/build.sh`, which also builds the user programs and kernel and generates a private build-tree signing key; then builds, seals, and installs Kiln. It creates:

- `build/user/kiln.elf`: sealed Kiln binary
- `kiln/run/iso/desktop.iso`: bootable desktop ISO
- `kiln/run/os/vdisk.img`: EFI disk containing Kiln
- `kiln/run/os/nv-base.img` and `kiln/run/os/nv2.img`: test data disks created from the small fixtures in `kiln/fixtures/`

After changing only Kiln, run `bash kiln/build-cloud.sh` again to rebuild and reinstall it. After changing the kernel or other OS code, run `bash kiln/build-cloud.sh --rebuild-os`. To compile and seal only Kiln, run `bash kiln/build-cloud.sh --app`.

The equivalent manual Kiln compilation, from the repository root after bootstrapping:

```sh
mkdir -p build/user
build/cudc examples/user/kiln.cud build/user/kiln.s --fs-ssa
build/fas -o build/user/kiln.o build/user/kiln.s
build/fld -o build/user/kiln.raw build/user/kiln.o
cp build/user/kiln.raw build/user/kiln.elf
build/cudseal examples/user/kiln.cud build/user/kiln.elf build/user/seal.key tests/unsafe/baseline.txt
```

Do not commit `build/user/seal.key`. Each fresh build tree generates its own key, so sealed binaries differ between clones even when the unsealed `build/user/kiln.raw` is identical. The kernel and Kiln must be built with the same key.

## Run tests

From the repository root:

```sh
python3 kiln/run/autotest.py
python3 kiln/run/verify_restore.py 10
```

The autotest should end with `ALL PASSED`. Set `KILN_AUTOTEST_FAST=0` to use the older, longer fixed timings. `verify_restore.py` takes an optional boot count, prefix, and disk path (default `kiln/run/os/nv2.img`). To recreate the initial data disks, remove `kiln/run/os/nv-base.img` and/or `kiln/run/os/nv2.img` and run `python3 kiln/run/prepare_testdisk.py`.

On a clean clone, `kiln/exports/` is absent because that directory is gitignored. The autotest generates `kiln/exports/blender-src/suzanne.obj` with Blender when that Stage 12 fixture is missing.

Benchmarks are `kiln/run/s22_bench_and_proof.py`, `kiln/run/s22_final_bench.py`, and `kiln/run/s42_bench.py`. The latter two use `/tmp/at15_suzanne.obj`, which the autotest generates. `s42_bench.py` also needs an older binary at `kiln/backup-stage41/kiln.elf`, which is not included in the repository; that benchmark rewrites the local ISO and disk images while switching builds.

Do not commit ISOs, disk images, screenshots, backups, exports, logs, or build outputs.

# ArmCanvas

[中文](README.md) · [Project plan](PROJECT_PLAN.md) · [Compatibility](docs/compatibility.md) · [Security](SECURITY.md)

ArmCanvas is a Chinese-first, split frontend/backend workbench for LeRobot beginners. It turns environment checks, wiring, calibration, teleoperation, dataset recording and review, training, and model inference into guided, durable workflows.

> Status: Phases 0–1 have acceptance evidence. The planned Phase 2–6 implementation is an unverified release candidate and still awaits consolidated software and hardware acceptance. The product now exposes real-hardware mode only; every motion still requires confirmation on its workflow page.

ArmCanvas is an independent community project and is not affiliated with Hugging Face, LeRobot, Seeed Studio, Intel, or Orbbec. It refuses to load LeRobot from a local `~/lerobot` checkout and instead uses the pinned upstream package in its own environment.

## Highlights

- beginner guidance and actionable diagnostics throughout the complete workflow;
- SO-ARM101 Pro voltage gates (Leader 5V, Follower 12V), stable serial mappings, motor setup, endpoint-based numeric calibration, and camera-backed teleoperation;
- OpenCV cameras, Intel RealSense RGB/depth, and explicit Orbbec RGB/UVC compatibility limits;
- Leader-to-Follower recording with Space-key episode start/finish, recovery, synchronized episode review, derived datasets, and guarded hardware replay;
- policy catalog, ACT-first training, metrics/checkpoints/resume, model assets, and guarded model inference;
- persistent jobs, resource locks, process-group cancellation, USB/USBFS diagnostics, and redacted support bundles.

## Quick start

On Ubuntu, install Miniforge/Miniconda, Git, Node.js 22, and npm, then use a dedicated environment:

```bash
git clone https://github.com/NeOLZZ/armcanvas.git
cd armcanvas
./scripts/install.sh --env armcanvas
./scripts/start.sh --env armcanvas
```

Open <http://127.0.0.1:4173>. For Intel RealSense, add `--with-realsense` to the installer. The unified launcher enables hardware capability directly, while wiring, workspace, and motion confirmations remain mandatory in the web workflow.

Hardware profiles are reused by the Leader/Follower USB serial-number pair. Legacy duplicates appear as one renameable profile while their camera and capture configuration remains available. LeRobot calibration JSON files live under `~/.local/share/armcanvas/lerobot/calibration` and are validated again at startup. A failed or interrupted recalibration attempt does not invalidate an existing valid file, while physical safety confirmations remain per-operation.

The initial target is Ubuntu x86_64, SO-ARM101, and OpenCV. RealSense and Jetson support await hardware acceptance. Orbbec is RGB/UVC-only because pinned LeRobot v0.6 has no native Orbbec depth adapter. See the [compatibility matrix](docs/compatibility.md) and [known issues](docs/releases/known-issues.md).

## Contributing and security

Read [CONTRIBUTING.md](CONTRIBUTING.md), [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md), and [SECURITY.md](SECURITY.md). Do not include tokens, private datasets, model weights, full diagnostic bundles, or serial numbers in public issues.

Licensed under [Apache-2.0](LICENSE).

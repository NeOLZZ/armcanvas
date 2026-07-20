# ArmCanvas

ArmCanvas is a Chinese-first visual workbench for beginners using LeRobot robotic arms. It turns setup, calibration, teleoperation, data collection, review, training, and evaluation into guided and recoverable workflows.

Phase 1 is complete. The repository now contains a Chinese beginner-oriented Web UI, read-only environment diagnostics, a persistent and reconnectable job system, and a hardware-free Mock Robot workflow. Real hardware setup remains disabled until Phase 2.

To install and start the current version:

```bash
./scripts/bootstrap_phase1.sh armcanvas
./scripts/dev.sh armcanvas
```

Open <http://127.0.0.1:5173>. See the Chinese README for safety boundaries and the full verification command.

See [README.md](README.md) for the primary Chinese documentation and [PROJECT_PLAN.md](PROJECT_PLAN.md) for the roadmap.

ArmCanvas is an independent community project and is not affiliated with or endorsed by Hugging Face or Seeed Studio.

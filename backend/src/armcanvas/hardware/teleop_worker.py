from __future__ import annotations

import argparse
import json
import signal
import time
from threading import Event

from armcanvas.compat.guard import assert_safe_lerobot_installation

STOP = Event()


def _stop(_signum, _frame) -> None:
    STOP.set()


def main() -> None:
    parser = argparse.ArgumentParser(description="ArmCanvas SO-101 isolated teleoperation worker")
    parser.add_argument("--leader-port", required=True)
    parser.add_argument("--follower-port", required=True)
    parser.add_argument("--profile-id", required=True)
    parser.add_argument("--fps", type=int, default=30)
    parser.add_argument("--max-relative-target", type=float, default=5.0)
    args = parser.parse_args()

    assert_safe_lerobot_installation()
    from lerobot.robots.so_follower.config_so_follower import SO101FollowerConfig
    from lerobot.robots.so_follower.so_follower import SO101Follower
    from lerobot.teleoperators.so_leader.config_so_leader import SO101LeaderConfig
    from lerobot.teleoperators.so_leader.so_leader import SO101Leader

    signal.signal(signal.SIGINT, _stop)
    signal.signal(signal.SIGTERM, _stop)
    leader = SO101Leader(
        SO101LeaderConfig(
            port=args.leader_port,
            id=f"armcanvas-{args.profile_id}-leader",
        )
    )
    follower = SO101Follower(
        SO101FollowerConfig(
            port=args.follower_port,
            id=f"armcanvas-{args.profile_id}-follower",
            max_relative_target=args.max_relative_target,
            disable_torque_on_disconnect=True,
        )
    )
    period = 1 / min(max(args.fps, 1), 60)
    try:
        leader.connect()
        follower.connect()
        print("遥操作已连接，Follower 移动目标限幅为 5 度", flush=True)
        while not STOP.is_set():
            started = time.perf_counter()
            observation = follower.get_observation()
            action = leader.get_action()
            sent = follower.send_action(action)
            telemetry = {
                "leader": {key: round(float(value), 3) for key, value in action.items()},
                "follower": {
                    key: round(float(value), 3) for key, value in observation.items() if key.endswith(".pos")
                },
                "sent": {key: round(float(value), 3) for key, value in sent.items()},
                "loop_ms": round((time.perf_counter() - started) * 1000, 2),
            }
            print("__ARMCANVAS_TELEMETRY__" + json.dumps(telemetry, separators=(",", ":")), flush=True)
            STOP.wait(max(period - (time.perf_counter() - started), 0))
    finally:
        cleanup_errors: list[str] = []
        try:
            if follower.is_connected:
                follower.disconnect()
        except Exception as exc:  # noqa: BLE001 - still attempt Leader cleanup
            cleanup_errors.append(f"Follower 断开失败：{exc!r}")
        try:
            if leader.is_connected:
                leader.disconnect()
        except Exception as exc:  # noqa: BLE001 - report after both cleanup attempts
            cleanup_errors.append(f"Leader 断开失败：{exc!r}")
        if cleanup_errors:
            raise RuntimeError("；".join(cleanup_errors))


if __name__ == "__main__":
    main()

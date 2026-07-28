import { Crosshair, RotateCcw } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import URDFLoader, { type URDFRobot } from "urdf-loader";

import type { NumericCalibrationEntry } from "../api/client";
import {
  calibratedToActualRaw,
  circularEncoderDelta,
  rawJointRadians,
} from "./so101Calibration";

const modelUrl = "/models/so101/so101_new_calib.urdf";

type Motor = NumericCalibrationEntry["motor"];
type CalibrationStage = "midpoint" | "range" | "verify";
const motorNames: Motor[] = [
  "shoulder_pan",
  "shoulder_lift",
  "elbow_flex",
  "wrist_flex",
  "wrist_roll",
  "gripper",
];

type Props = {
  entries: NumericCalibrationEntry[];
  invalidMotors: ReadonlySet<Motor>;
  positions: Partial<Record<Motor, number>>;
  stage: CalibrationStage;
};

type CameraPreset = "front" | "perspective";

function gripperRadians(
  value: number,
  entry: NumericCalibrationEntry,
  calibrated: boolean,
): number {
  const actualRaw = calibrated
    ? calibratedToActualRaw(value, entry.midpoint_raw)
    : value;
  const endpointA = circularEncoderDelta(
    entry.endpoint_a_raw,
    entry.midpoint_raw,
  );
  const endpointB = circularEncoderDelta(
    entry.endpoint_b_raw,
    entry.midpoint_raw,
  );
  const current = circularEncoderDelta(actualRaw, entry.midpoint_raw);
  const lower = Math.min(endpointA, endpointB);
  const upper = Math.max(endpointA, endpointB);
  const fraction =
    upper - lower >= 100
      ? THREE.MathUtils.clamp((current - lower) / (upper - lower), 0, 1)
      : 0.5;

  return THREE.MathUtils.lerp(-0.174533, 1.74533, fraction);
}

function disposeRobot(robot: URDFRobot): void {
  robot.traverse((child) => {
    if (!(child instanceof THREE.Mesh)) return;
    child.geometry.dispose();
    const materials = Array.isArray(child.material)
      ? child.material
      : [child.material];
    materials.forEach((material) => material.dispose());
  });
}

export function So101UrdfViewer({
  entries,
  invalidMotors,
  positions,
  stage,
}: Props) {
  const hostRef = useRef<HTMLDivElement>(null);
  const robotRef = useRef<URDFRobot | undefined>(undefined);
  const frameRobotRef = useRef<(preset?: CameraPreset) => void>(() => undefined);
  const markersRef = useRef<Partial<Record<Motor, THREE.Mesh>>>({});
  const [loadState, setLoadState] = useState<"loading" | "ready" | "failed">(
    "loading",
  );

  const frameRobot = useCallback((preset: CameraPreset = "perspective") => {
    frameRobotRef.current(preset);
  }, []);

  useEffect(() => {
    const host = hostRef.current;
    if (!host) return;

    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0xf6f7fb);

    const camera = new THREE.PerspectiveCamera(38, 1, 0.001, 100);

    const renderer = new THREE.WebGLRenderer({
      antialias: true,
      powerPreference: "high-performance",
    });
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.domElement.setAttribute("aria-label", "SO-101 三维姿态参考");
    renderer.domElement.setAttribute("role", "img");
    host.append(renderer.domElement);

    const controls = new OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;
    controls.dampingFactor = 0.08;
    controls.minDistance = 0.18;
    controls.maxDistance = 2.2;

    scene.add(new THREE.HemisphereLight(0xffffff, 0x536073, 2.2));
    const keyLight = new THREE.DirectionalLight(0xffffff, 2.6);
    keyLight.position.set(0.8, 1.2, 0.9);
    scene.add(keyLight);
    const fillLight = new THREE.DirectionalLight(0xbfc7ff, 1.2);
    fillLight.position.set(-0.7, 0.5, -0.5);
    scene.add(fillLight);

    const grid = new THREE.GridHelper(0.8, 16, 0xc9cddd, 0xe3e6ee);
    scene.add(grid);

    const resize = () => {
      const width = Math.max(host.clientWidth, 1);
      const height = Math.max(host.clientHeight, 1);
      renderer.setSize(width, height, false);
      camera.aspect = width / height;
      camera.updateProjectionMatrix();
    };
    const resizeObserver = new ResizeObserver(resize);
    resizeObserver.observe(host);
    resize();

    const frameLoadedRobot = (preset: CameraPreset = "perspective") => {
      const robot = robotRef.current;
      if (!robot) return;
      const box = new THREE.Box3().setFromObject(robot);
      if (box.isEmpty()) return;
      const sphere = box.getBoundingSphere(new THREE.Sphere());
      const radius = Math.max(sphere.radius, 0.15);
      controls.target.copy(sphere.center);
      if (preset === "front") {
        camera.position.set(
          sphere.center.x,
          sphere.center.y + radius * 0.15,
          sphere.center.z + radius * 2.8,
        );
      } else {
        camera.position.set(
          sphere.center.x + radius * 2.1,
          sphere.center.y + radius * 1.25,
          sphere.center.z + radius * 2.1,
        );
      }
      camera.near = Math.max(radius / 100, 0.001);
      camera.far = radius * 100;
      camera.updateProjectionMatrix();
      controls.update();
      grid.position.y = box.min.y - 0.003;
    };
    frameRobotRef.current = frameLoadedRobot;

    const manager = new THREE.LoadingManager();
    manager.onLoad = () => {
      frameLoadedRobot();
      setLoadState("ready");
    };
    const loader = new URDFLoader(manager);
    loader.parseCollision = false;
    loader.load(
      modelUrl,
      (robot) => {
        robot.rotation.x = -Math.PI / 2;
        robotRef.current = robot;
        scene.add(robot);

        const markerGeometry = new THREE.SphereGeometry(0.009, 18, 18);
        for (const motor of motorNames) {
          const joint = robot.joints[motor];
          if (!joint) continue;
          const marker = new THREE.Mesh(
            markerGeometry,
            new THREE.MeshStandardMaterial({
              color: 0x5a61cf,
              emissive: 0x1b1f62,
              emissiveIntensity: 0.28,
            }),
          );
          joint.add(marker);
          markersRef.current[motor] = marker;
        }
        frameLoadedRobot();
      },
      undefined,
      () => setLoadState("failed"),
    );

    renderer.setAnimationLoop(() => {
      controls.update();
      renderer.render(scene, camera);
    });

    return () => {
      renderer.setAnimationLoop(null);
      resizeObserver.disconnect();
      controls.dispose();
      if (robotRef.current) {
        disposeRobot(robotRef.current);
      }
      renderer.dispose();
      renderer.domElement.remove();
      robotRef.current = undefined;
      markersRef.current = {};
      frameRobotRef.current = () => undefined;
    };
  }, []);

  useEffect(() => {
    const robot = robotRef.current;
    if (!robot) return;

    for (const entry of entries) {
      const position = positions[entry.motor];
      if (typeof position !== "number") continue;
      const radians =
        entry.motor === "gripper"
          ? gripperRadians(position, entry, stage === "verify")
          : rawJointRadians(
              position,
              entry.midpoint_raw,
              stage === "verify",
            );
      robot.setJointValue(entry.motor, radians);
    }

    for (const entry of entries) {
      const marker = markersRef.current[entry.motor];
      if (!marker || !(marker.material instanceof THREE.MeshStandardMaterial)) {
        continue;
      }
      const invalid = invalidMotors.has(entry.motor);
      marker.material.color.setHex(invalid ? 0xe49a2e : 0x5a61cf);
      marker.material.emissive.setHex(invalid ? 0x8b4300 : 0x1b1f62);
      marker.scale.setScalar(invalid ? 1.35 : 1);
    }
  }, [entries, invalidMotors, loadState, positions, stage]);

  return (
    <section className="card so101-viewer-card" aria-label="SO-101 三维模型">
      <header>
        <div>
          <span className="eyebrow">SO-101 URDF</span>
          <h2>当前姿态参考</h2>
          <p>拖动旋转、滚轮缩放；橙色关节点表示当前校准项需要重新调整。</p>
        </div>
        <div className="so101-viewer-actions">
          <button
            className="button button-secondary"
            onClick={() => frameRobot("front")}
            type="button"
          >
            <Crosshair size={14} /> 正视
          </button>
          <button
            className="button button-secondary"
            onClick={() => frameRobot()}
            type="button"
          >
            <RotateCcw size={14} /> 重置视角
          </button>
        </div>
      </header>
      <div className="so101-viewer-host" ref={hostRef}>
        {loadState === "loading" && (
          <div className="so101-viewer-message">正在加载本地 SO-101 模型…</div>
        )}
        {loadState === "failed" && (
          <div className="so101-viewer-message error">
            模型加载失败，校准读数仍可正常使用。
          </div>
        )}
      </div>
      <footer className="so101-joint-legend">
        {entries.map((entry) => {
          const position = positions[entry.motor];
          const radians =
            typeof position === "number"
              ? rawJointRadians(
                  position,
                  entry.midpoint_raw,
                  stage === "verify",
                )
              : undefined;
          return (
            <span
              className={invalidMotors.has(entry.motor) ? "invalid" : ""}
              key={entry.motor}
            >
              <i />
              <b>{entry.motor}</b>
              <small>
                {typeof radians === "number"
                  ? `${THREE.MathUtils.radToDeg(radians).toFixed(1)}°`
                  : "暂无读数"}
              </small>
            </span>
          );
        })}
      </footer>
      <p className="so101-viewer-note">
        模型用于判断关节方向和大致姿态，不代替物理限位检查，也不会向机械臂发送动作。
      </p>
    </section>
  );
}

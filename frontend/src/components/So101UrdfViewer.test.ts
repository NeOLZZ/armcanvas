import { describe, expect, it } from "vitest";

import {
  calibratedRange,
  circularEncoderDelta,
  rawJointRadians,
  rawToCalibrated,
} from "./so101Calibration";

describe("SO-101 URDF 坐标换算", () => {
  it("按 12 位环形坐标计算跨零点的最短差值", () => {
    expect(circularEncoderDelta(40, 4000)).toBe(136);
    expect(circularEncoderDelta(3900, 100)).toBe(-296);
  });

  it("把校准后的 LeRobot 中心坐标还原成 URDF 零位", () => {
    expect(rawJointRadians(2047, 380, true)).toBeCloseTo(0);
    expect(rawJointRadians(380, 380, false)).toBeCloseTo(0);
  });

  it("把跨零点原始端点转换为中点位于 2047 的实际范围", () => {
    expect(rawToCalibrated(3121, 4091)).toBe(1077);
    expect(rawToCalibrated(966, 4091)).toBe(3018);
    expect(calibratedRange(3121, 966, 4091)).toEqual({
      min: 1077,
      max: 3018,
    });
  });
});

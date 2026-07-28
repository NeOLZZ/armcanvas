import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  Gauge,
  RefreshCw,
  RotateCcw,
  Save,
  ShieldCheck,
} from "lucide-react";
import { lazy, Suspense, useMemo, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";

import type { NumericCalibrationEntry } from "../api/client";
import {
  useCancelJob,
  useJob,
  useJobEvents,
  useNumericCalibrationLive,
  useNumericCalibrationCommand,
} from "../api/queries";
import { ErrorPanel, LoadingPanel } from "../components/Feedback";
import {
  calibratedRange,
  rawToCalibrated,
} from "../components/so101Calibration";

const So101UrdfViewer = lazy(() =>
  import("../components/So101UrdfViewer").then((module) => ({
    default: module.So101UrdfViewer,
  })),
);

const motorLabels: Record<NumericCalibrationEntry["motor"], string> = {
  shoulder_pan: "1 · 底座旋转",
  shoulder_lift: "2 · 肩部抬升",
  elbow_flex: "3 · 肘关节",
  wrist_flex: "4 · 腕部俯仰",
  wrist_roll: "5 · 腕部旋转",
  gripper: "6 · 夹爪",
};
const fullTurnMotor: NumericCalibrationEntry["motor"] = "wrist_roll";
const encoderResolution = 4096;
const halfTurn = 2047;
const terminalStates = new Set(["succeeded", "failed", "cancelled", "interrupted"]);

type CalibrationStage = "midpoint" | "range" | "verify";
type NumericState = {
  sequence: number;
  stage: CalibrationStage;
  saved: boolean;
  positions: Partial<Record<NumericCalibrationEntry["motor"], number>>;
  capturedEndpoints: Partial<
    Record<NumericCalibrationEntry["motor"], Array<"a" | "b">>
  >;
  entries: NumericCalibrationEntry[];
};

function readNumericState(
  events: ReturnType<typeof useJobEvents>["data"],
): NumericState | undefined {
  if (!events) return undefined;
  for (const event of [...events.items].reverse()) {
    const payload = event.payload;
    if (
      event.kind !== "numeric_calibration_state" ||
      payload.event !== "state" ||
      !Array.isArray(payload.entries) ||
      typeof payload.positions !== "object" ||
      payload.positions === null
    ) {
      continue;
    }
    return {
      sequence: event.sequence,
      stage:
        payload.stage === "midpoint" || payload.stage === "verify"
          ? payload.stage
          : "range",
      saved: payload.saved === true,
      positions: payload.positions as NumericState["positions"],
      capturedEndpoints:
        typeof payload.captured_endpoints === "object" &&
        payload.captured_endpoints !== null
          ? (payload.captured_endpoints as NumericState["capturedEndpoints"])
          : {},
      entries: payload.entries as NumericCalibrationEntry[],
    };
  }
  return undefined;
}

function rangeInvalidReason(entry: NumericCalibrationEntry): string | undefined {
  if (entry.motor === fullTurnMotor) return undefined;
  if (
    !Number.isInteger(entry.endpoint_a_raw) ||
    !Number.isInteger(entry.endpoint_b_raw) ||
    entry.endpoint_a_raw < 0 ||
    entry.endpoint_a_raw > 4095 ||
    entry.endpoint_b_raw < 0 ||
    entry.endpoint_b_raw > 4095
  ) {
    return "两个端点都需为 0～4095 的整数";
  }
  if (!Number.isInteger(entry.midpoint_raw) || entry.midpoint_raw < 0 || entry.midpoint_raw > 4094) {
    return "会话开始时的中心参考值无效，请重新开始";
  }
  const circularDelta = (value: number) =>
    ((value - entry.midpoint_raw + encoderResolution / 2) % encoderResolution +
      encoderResolution) %
      encoderResolution -
    encoderResolution / 2;
  const endpointA = entry.midpoint_raw + circularDelta(entry.endpoint_a_raw);
  const endpointB = entry.midpoint_raw + circularDelta(entry.endpoint_b_raw);
  const rangeMin = Math.min(endpointA, endpointB);
  const rangeMax = Math.max(endpointA, endpointB);
  if (rangeMax - rangeMin < 100) {
    return "两个端点至少需要相差 100 个计数";
  }
  if (!(rangeMin < entry.midpoint_raw && entry.midpoint_raw < rangeMax)) {
    if (
      entry.midpoint_raw === entry.endpoint_a_raw ||
      entry.midpoint_raw === entry.endpoint_b_raw
    ) {
      return "中间参考与端点重合，请先摆到中间再重新采用参考姿态";
    }
    return "中间参考不在两个端点之间，请先摆到中间再重新采用参考姿态";
  }
  return undefined;
}

function invalidReason(entry: NumericCalibrationEntry): string | undefined {
  const rangeError = rangeInvalidReason(entry);
  if (rangeError) return rangeError;
  if (!Number.isInteger(entry.midpoint_raw) || entry.midpoint_raw < 0 || entry.midpoint_raw > 4094) {
    return "中心值需为 0～4094 的整数";
  }
  if (entry.motor === fullTurnMotor) return undefined;
  const offset = entry.midpoint_raw - 2047;
  const convertedA =
    ((entry.endpoint_a_raw - offset) % encoderResolution + encoderResolution) %
    encoderResolution;
  const convertedB =
    ((entry.endpoint_b_raw - offset) % encoderResolution + encoderResolution) %
    encoderResolution;
  const rangeMin = Math.min(convertedA, convertedB);
  const rangeMax = Math.max(convertedA, convertedB);
  if (!(rangeMin < halfTurn && halfTurn < rangeMax)) {
    return "中心值必须位于两个端点之间";
  }
  return undefined;
}

function actualRangeFor(
  entry: NumericCalibrationEntry,
): { min: number; max: number } | undefined {
  if (entry.motor === fullTurnMotor) {
    return { min: 0, max: 4095 };
  }
  if (
    !Number.isInteger(entry.endpoint_a_raw) ||
    !Number.isInteger(entry.endpoint_b_raw) ||
    !Number.isInteger(entry.midpoint_raw)
  ) {
    return undefined;
  }
  return calibratedRange(
    entry.endpoint_a_raw,
    entry.endpoint_b_raw,
    entry.midpoint_raw,
  );
}

export function NumericCalibrationPage() {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const jobId = params.get("job") ?? undefined;
  const profileId = params.get("profile") ?? "";
  const role = params.get("role") === "follower" ? "follower" : "leader";
  const job = useJob(jobId);
  const events = useJobEvents(jobId);
  const terminal = Boolean(job.data && terminalStates.has(job.data.state));
  const live = useNumericCalibrationLive(jobId, !terminal);
  const send = useNumericCalibrationCommand();
  const cancel = useCancelJob();
  const remoteState = useMemo(() => readNumericState(events.data), [events.data]);
  const [draft, setDraft] = useState<{
    sequence: number;
    entries: NumericCalibrationEntry[];
  }>();
  const [motionConfirmed, setMotionConfirmed] = useState(false);
  const entries =
    draft && (!remoteState || draft.sequence >= remoteState.sequence)
      ? draft.entries
      : (remoteState?.entries ?? []);
  const setEntries = (
    update: (current: NumericCalibrationEntry[]) => NumericCalibrationEntry[],
  ) => {
    setDraft((current) => {
      const sequence = remoteState?.sequence ?? 0;
      const base =
        current && current.sequence >= sequence
          ? current.entries
          : (remoteState?.entries ?? []);
      return { sequence, entries: update(base) };
    });
  };

  const rangeErrors = entries
    .map((entry) => ({ motor: entry.motor, reason: rangeInvalidReason(entry) }))
    .filter((item) => item.reason);
  const errors = entries
    .map((entry) => ({ motor: entry.motor, reason: invalidReason(entry) }))
    .filter((item) => item.reason);
  const rangesValid = entries.length === 6 && rangeErrors.length === 0;
  const capturedEndpointCount = entries.reduce(
    (count, entry) =>
      entry.motor === fullTurnMotor
        ? count
        : count +
          (remoteState?.capturedEndpoints[entry.motor]?.includes("a") ? 1 : 0) +
          (remoteState?.capturedEndpoints[entry.motor]?.includes("b") ? 1 : 0),
    0,
  );
  const allEndpointsCaptured = entries.length === 6 && capturedEndpointCount === 10;
  const valid = entries.length === 6 && errors.length === 0;
  const stage = remoteState?.stage ?? "range";
  const invalidMotors = new Set(
    (stage === "range" ? rangeErrors : errors).map((item) => item.motor),
  );
  const saved = remoteState?.saved ?? false;
  const liveAvailable =
    !terminal && live.data?.available === true && !live.isRefetchError;
  const liveFrame = liveAvailable ? live.data : undefined;
  const livePositions =
    liveFrame && Object.keys(liveFrame.positions).length === 6
      ? (liveFrame.positions as NumericState["positions"])
      : (remoteState?.positions ?? {});
  const latestFeedback = events.data?.items
    .filter((event) => event.kind === "numeric_calibration_state")
    .at(-1);
  const latestFeedbackEvent = latestFeedback?.payload.event;
  const latestFeedbackMessage =
    typeof latestFeedback?.payload.message === "string"
      ? latestFeedback.payload.message
      : undefined;

  const updateEntry = (
    motor: NumericCalibrationEntry["motor"],
    field: "midpoint_raw" | "endpoint_a_raw" | "endpoint_b_raw",
    value: number,
  ) => {
    setEntries((current) =>
      current.map((entry) =>
        entry.motor === motor
          ? {
              ...entry,
              [field]: value,
            }
          : entry,
      ),
    );
  };

  const command = (
    value:
      | { action: "snapshot" | "capture_reference" | "finish" }
      | {
          action: "capture_endpoint";
          motor: NumericCalibrationEntry["motor"];
          endpoint: "a" | "b";
        }
      | { action: "capture_all_endpoints"; endpoint: "a" | "b" }
      | { action: "set_ranges" | "save"; entries: NumericCalibrationEntry[] }
      | {
          action: "jog";
          motor: NumericCalibrationEntry["motor"];
          delta: number;
          confirm_motion: true;
        },
  ) => {
    if (!jobId) return;
    send.mutate({ jobId, command: value });
  };

  if (!jobId) {
    return (
      <div className="page-stack narrow-page">
        <div className="blocker-box">
          <AlertTriangle size={18} />
          <div>
            <strong>没有数值校准会话</strong>
            <p>请从舵机与校准页面选择 Leader 或 Follower 后开始。</p>
            <button className="text-button" onClick={() => navigate("/setup/calibration")}>
              返回校准页面
            </button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="page-stack narrow-page numeric-calibration-page">
      <section className="page-hero compact-hero">
        <div>
          <span className="eyebrow">
            <Gauge size={15} /> {role === "leader" ? "Leader" : "Follower"} · 数值辅助校准
          </span>
          <h1>采集五个限位轴，再自动计算中心</h1>
          <p>
            第 5 轴 wrist_roll 使用固定 0～4095 全量程；其他轴以会话开始姿态为环形编码参考。
          </p>
        </div>
        <button
          className="button button-secondary"
          onClick={() => navigate(`/setup/calibration?profile=${profileId}`)}
        >
          <ArrowLeft size={15} /> 返回流程
        </button>
      </section>

      <div className="numeric-safety-strip">
        <ShieldCheck size={20} />
        <div>
          <strong>会话期间默认释放全部扭矩</strong>
          <p>
            请一直扶住机械臂。只有最后的 ±5°/±5% 验证会短暂启用单个舵机，动作结束立即释放。
          </p>
        </div>
        <button
          className="button button-danger"
          disabled={cancel.isPending || terminal}
          onClick={() =>
            cancel.mutate(jobId, {
              onSuccess: () => navigate(`/setup/calibration?profile=${profileId}`),
            })
          }
        >
          <RotateCcw size={15} /> {saved ? "停止会话" : "取消并恢复原值"}
        </button>
      </div>

      {job.isPending && <LoadingPanel message="正在启动隔离校准会话" />}
      {job.error && <ErrorPanel error={job.error} retry={() => void job.refetch()} />}
      {events.error && <ErrorPanel error={events.error} retry={() => void events.refetch()} />}
      {send.error && <ErrorPanel error={send.error} />}
      {cancel.error && <ErrorPanel error={cancel.error} />}
      {latestFeedbackEvent === "command_error" && latestFeedbackMessage && (
        <div className="blocker-box">
          <AlertTriangle size={18} />
          <div>
            <strong>这次操作没有执行</strong>
            <p>{latestFeedbackMessage}</p>
          </div>
        </div>
      )}
      {job.data && terminal && (
        <div className={job.data.state === "succeeded" ? "success-box" : "blocker-box"}>
          {job.data.state === "succeeded" ? <CheckCircle2 size={18} /> : <AlertTriangle size={18} />}
          <span>
            <strong>{job.data.message}</strong>
            <small>
              {job.data.state === "succeeded"
                ? "这条臂的数值校准已计入校准进度。"
                : "未保存的寄存器修改会由隔离进程尝试恢复。"}
            </small>
          </span>
        </div>
      )}

      {!remoteState && !terminal && <LoadingPanel message="正在连接舵机并读取 6 个当前位置" />}

      {remoteState && (
        <>
          <div className="numeric-stepper" aria-label="数值校准步骤">
            {[
              ["range", "1", "采集两个端点"],
              ["midpoint", "2", "确认自动中心"],
              ["verify", "3", "低速验证"],
            ].map(([key, number, label]) => {
              const order = { range: 0, midpoint: 1, verify: 2 };
              const done = order[stage] > order[key as CalibrationStage];
              const active = stage === key;
              return (
                <div className={`${active ? "active " : ""}${done ? "done" : ""}`} key={key}>
                  <span>{done ? <CheckCircle2 size={14} /> : number}</span>
                  <strong>{label}</strong>
                </div>
              );
            })}
          </div>

          {stage === "range" &&
            allEndpointsCaptured &&
            rangeErrors.length > 0 && (
              <div className="numeric-reference-warning">
                <AlertTriangle size={18} />
                <div>
                  <strong>端点已经记录，但中间参考姿态不正确</strong>
                  <p>
                    {rangeErrors
                      .map((item) => motorLabels[item.motor])
                      .join("、")}
                    的会话参考值落在端点上或端点区间外。请把整条机械臂摆回大致中间姿态，
                    再点击下方“采用当前姿态为中间参考”，随后重新采集 A/B。
                  </p>
                </div>
              </div>
            )}

          <Suspense
            fallback={
              <section className="card so101-viewer-card so101-viewer-fallback">
                正在准备 SO-101 三维姿态参考…
              </section>
            }
          >
            <So101UrdfViewer
              entries={entries}
              invalidMotors={invalidMotors}
              positions={livePositions}
              stage={stage}
            />
          </Suspense>

          <section className="card numeric-calibration-card">
            <header className="numeric-card-header">
              <div>
                <span className="eyebrow">实时读数</span>
                <h2>
                  {stage === "range"
                    ? "手动移动五个限位轴，分别记录两个安全端点"
                    : stage === "midpoint"
                      ? "检查系统自动计算的中心值"
                      : "校准已保存，按需做小幅验证"}
                </h2>
                <p>
                  {stage === "range"
                    ? "启动会话前应把关节放在大致中间姿态；A/B 可以跨过 0/4095，系统会按环形坐标计算。"
                    : stage === "midpoint"
                      ? "下面显示即将写入 LeRobot 的实际范围，中点统一为 2047；原始环形中心仍可按需微调。"
                      : "当前读数和限位均显示为 LeRobot 校准坐标；点动按钮使用度数或夹爪百分比。"}
                </p>
              </div>
              <div className="numeric-live-actions">
                <span
                  className={`numeric-live-status ${liveAvailable ? "active" : ""}`}
                >
                  <i />
                  <span>
                    <strong>
                      {liveAvailable ? "实时读取中 · 10 Hz" : "正在等待实时读数"}
                    </strong>
                    <small>
                      {liveAvailable
                        ? `第 ${liveFrame?.sequence ?? 0} 帧 · 延迟约 ${liveFrame?.age_ms ?? 0} ms`
                        : "连接后会自动更新表格和三维模型"}
                    </small>
                  </span>
                </span>
                <button
                  className="button button-secondary"
                  disabled={send.isPending || terminal}
                  onClick={() => command({ action: "snapshot" })}
                >
                  <RefreshCw size={15} /> 立即读取
                </button>
              </div>
            </header>

            {stage !== "range" && (
              <div className="actual-coordinate-banner">
                <CheckCircle2 size={18} />
                <div>
                  <strong>当前显示的是 LeRobot 写入后的实际范围</strong>
                  <p>
                    原始环形编码已换算为连续范围，每行应满足“实际最小值 ＜
                    2047 ＜ 实际最大值”。
                  </p>
                </div>
              </div>
            )}

            <div className="numeric-table-wrap">
              <table className="numeric-calibration-table">
                <thead>
                  {stage === "range" ? (
                    <tr>
                      <th>关节</th>
                      <th>当前原始读数</th>
                      <th>原始端点 A</th>
                      <th>原始端点 B</th>
                      <th>中间参考</th>
                      <th>坐标说明</th>
                    </tr>
                  ) : (
                    <tr>
                      <th>关节</th>
                      <th>当前实际读数</th>
                      <th>实际最小值</th>
                      <th>实际中点</th>
                      <th>实际最大值</th>
                      <th>原始编码换算</th>
                    </tr>
                  )}
                </thead>
                <tbody>
                  {entries.map((entry) => {
                    const isFullTurn = entry.motor === fullTurnMotor;
                    const reason =
                      stage === "range" ? rangeInvalidReason(entry) : invalidReason(entry);
                    const actualRange = actualRangeFor(entry);
                    const livePosition = livePositions[entry.motor];
                    const actualCurrent =
                      typeof livePosition === "number"
                        ? stage === "midpoint"
                          ? rawToCalibrated(livePosition, entry.midpoint_raw)
                          : livePosition
                        : undefined;
                    return (
                      <tr className={reason ? "invalid" : ""} key={entry.motor}>
                        <th>
                          <strong>{motorLabels[entry.motor]}</strong>
                          <small>{entry.motor}</small>
                        </th>
                        {stage === "range" ? (
                          <>
                            <td>
                              <b>{livePosition ?? "—"}</b>
                            </td>
                            <td>
                              {isFullTurn ? (
                                <span className="fixed-coordinate">无需记录</span>
                              ) : (
                                <>
                                  <input
                                    aria-label={`${motorLabels[entry.motor]}原始端点 A`}
                                    type="number"
                                    min={0}
                                    max={4095}
                                    value={entry.endpoint_a_raw}
                                    onChange={(event) =>
                                      updateEntry(
                                        entry.motor,
                                        "endpoint_a_raw",
                                        event.currentTarget.valueAsNumber,
                                      )
                                    }
                                  />
                                  <button
                                    className="mini-action"
                                    disabled={send.isPending}
                                    onClick={() =>
                                      command({
                                        action: "capture_endpoint",
                                        motor: entry.motor,
                                        endpoint: "a",
                                      })
                                    }
                                  >
                                    {remoteState.capturedEndpoints[entry.motor]?.includes("a")
                                      ? "已记录 A"
                                      : "记录当前"}
                                  </button>
                                </>
                              )}
                            </td>
                            <td>
                              {isFullTurn ? (
                                <span className="fixed-coordinate">无需记录</span>
                              ) : (
                                <>
                                  <input
                                    aria-label={`${motorLabels[entry.motor]}原始端点 B`}
                                    type="number"
                                    min={0}
                                    max={4095}
                                    value={entry.endpoint_b_raw}
                                    onChange={(event) =>
                                      updateEntry(
                                        entry.motor,
                                        "endpoint_b_raw",
                                        event.currentTarget.valueAsNumber,
                                      )
                                    }
                                  />
                                  <button
                                    className="mini-action"
                                    disabled={send.isPending}
                                    onClick={() =>
                                      command({
                                        action: "capture_endpoint",
                                        motor: entry.motor,
                                        endpoint: "b",
                                      })
                                    }
                                  >
                                    {remoteState.capturedEndpoints[entry.motor]?.includes("b")
                                      ? "已记录 B"
                                      : "记录当前"}
                                  </button>
                                </>
                              )}
                            </td>
                            <td>
                              <b>{entry.midpoint_raw}</b>
                              <small className="coordinate-caption">
                                会话参考
                              </small>
                            </td>
                            <td>
                              <span className="fixed-coordinate">
                                {isFullTurn
                                  ? "固定全量程 0～4095"
                                  : "12 位环形原始坐标"}
                              </span>
                              {reason && <small className="numeric-error">{reason}</small>}
                            </td>
                          </>
                        ) : (
                          <>
                            <td>
                              <b>
                                {typeof actualCurrent === "number" &&
                                Number.isFinite(actualCurrent)
                                  ? actualCurrent
                                  : "—"}
                              </b>
                              <small className="coordinate-caption">
                                LeRobot 坐标
                              </small>
                            </td>
                            <td>
                              <strong className="actual-limit-value">
                                {actualRange?.min ?? "—"}
                              </strong>
                            </td>
                            <td>
                              <strong className="actual-center-value">2047</strong>
                              <small className="coordinate-caption">固定中点</small>
                            </td>
                            <td>
                              <strong className="actual-limit-value">
                                {actualRange?.max ?? "—"}
                              </strong>
                            </td>
                            <td>
                              <div className="raw-coordinate-detail">
                                {isFullTurn ? (
                                  <small>
                                    第 5 轴不采集端点，实际范围固定为 0～4095
                                  </small>
                                ) : (
                                  <small>
                                    原始 A {entry.endpoint_a_raw} · 中点{" "}
                                    {entry.midpoint_raw} · B {entry.endpoint_b_raw}
                                  </small>
                                )}
                                {stage === "midpoint" && (
                                  <label className="raw-midpoint-editor">
                                    <span>微调原始中点</span>
                                    <input
                                      aria-label={`${motorLabels[entry.motor]}原始中点微调`}
                                      type="number"
                                      min={0}
                                      max={4094}
                                      value={entry.midpoint_raw}
                                      onChange={(event) =>
                                        updateEntry(
                                          entry.motor,
                                          "midpoint_raw",
                                          event.currentTarget.valueAsNumber,
                                        )
                                      }
                                    />
                                  </label>
                                )}
                              </div>
                              {reason && <small className="numeric-error">{reason}</small>}
                            </td>
                          </>
                        )}
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>

            {stage === "range" && (
              <>
                <div className="range-guide">
                  <strong>正确顺序：先记录中间参考，再采集两个端点</strong>
                  <p>
                    ① 把所有关节摆在大致中间位置并采用参考；② 移到第一侧记录 A；③
                    移到另一侧记录 B。端点不要顶死打印件，建议从物理极限回退约
                    20～50 个计数。第 5 轴 wrist_roll 不采集端点。
                  </p>
                  <button
                    className="button button-secondary"
                    disabled={send.isPending}
                    onClick={() => command({ action: "capture_reference" })}
                  >
                    采用当前姿态为中间参考
                  </button>
                  <small>重新采用参考姿态会清空已经记录的 A/B 端点。</small>
                </div>
                <div className="numeric-card-actions">
                  <div>
                    <button
                      className="button button-secondary"
                      disabled={send.isPending}
                      onClick={() =>
                        command({ action: "capture_all_endpoints", endpoint: "a" })
                      }
                    >
                      全部记录为端点 A
                    </button>
                    <button
                      className="button button-secondary"
                      disabled={send.isPending}
                      onClick={() =>
                        command({ action: "capture_all_endpoints", endpoint: "b" })
                      }
                    >
                      全部记录为端点 B
                    </button>
                  </div>
                  <span>
                    {!allEndpointsCaptured
                      ? `已手动记录 ${capturedEndpointCount}/10 个端点`
                      : rangesValid
                        ? "五个限位轴的两个端点均已记录"
                        : `还有 ${rangeErrors.length} 行需要调整`}
                  </span>
                  <button
                    className="button button-primary"
                    disabled={
                      !allEndpointsCaptured || !rangesValid || send.isPending || terminal
                    }
                    onClick={() => command({ action: "set_ranges", entries })}
                  >
                    确认端点并自动计算中心
                  </button>
                </div>
              </>
            )}

            {stage === "midpoint" && (
              <>
                <div className="range-guide">
                  <strong>实际范围已经换算完成</strong>
                  <p>
                    系统用原始中心写入 Homing Offset，使当前物理中点在 LeRobot
                    坐标中固定为 2047；表格显示的最小值和最大值就是保存后的真实限位。
                    第 5 轴量程固定为 0～4095。
                  </p>
                </div>
                <div className="numeric-card-actions">
                  <span>{valid ? "中心与转换后限位检查通过" : `还有 ${errors.length} 行需要调整`}</span>
                  <button
                    className="button button-primary"
                    disabled={!valid || send.isPending || terminal}
                    onClick={() => command({ action: "save", entries })}
                  >
                    <Save size={15} /> 写入并保存校准
                  </button>
                </div>
              </>
            )}
          </section>

          {stage === "verify" && (
            <section className="card numeric-verify-card">
              <div>
                <span className="eyebrow">可选步骤</span>
                <h2>逐个舵机做小幅低速验证</h2>
                <p>
                  每次只移动一个关节，最大变化 5°；夹爪为 5%。目标接近保存的限位时后端会拒绝执行。
                </p>
              </div>
              <label className={`motion-confirm ${motionConfirmed ? "confirmed" : ""}`}>
                <input
                  type="checkbox"
                  checked={motionConfirmed}
                  onChange={(event) => setMotionConfirmed(event.target.checked)}
                />
                <span>
                  <ShieldCheck size={18} />
                </span>
                <div>
                  <strong>我已扶稳机械臂，工作区无人，并准备随时断电</strong>
                  <p>每一次点击只确认一次受限点动；不会持续启用扭矩。</p>
                </div>
              </label>
              <div className="numeric-jog-grid">
                {entries.map((entry) => (
                  <div key={entry.motor}>
                    <span>
                      <strong>{motorLabels[entry.motor]}</strong>
                      <small>当前 {livePositions[entry.motor] ?? "—"}</small>
                    </span>
                    <button
                      className="button button-secondary"
                      disabled={!motionConfirmed || send.isPending || terminal}
                      onClick={() =>
                        command({
                          action: "jog",
                          motor: entry.motor,
                          delta: -5,
                          confirm_motion: true,
                        })
                      }
                    >
                      -5{entry.motor === "gripper" ? "%" : "°"}
                    </button>
                    <button
                      className="button button-secondary"
                      disabled={!motionConfirmed || send.isPending || terminal}
                      onClick={() =>
                        command({
                          action: "jog",
                          motor: entry.motor,
                          delta: 5,
                          confirm_motion: true,
                        })
                      }
                    >
                      +5{entry.motor === "gripper" ? "%" : "°"}
                    </button>
                  </div>
                ))}
              </div>
              <div className="numeric-card-actions">
                <span>验证不是保存校准的必要条件。</span>
                <button
                  className="button button-primary"
                  disabled={send.isPending || terminal}
                  onClick={() => command({ action: "finish" })}
                >
                  <CheckCircle2 size={15} /> 完成并释放串口
                </button>
              </div>
            </section>
          )}
        </>
      )}
    </div>
  );
}

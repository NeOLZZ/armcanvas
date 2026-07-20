import { AlertTriangle, Check as CheckIcon, CircleDot, XCircle } from "lucide-react";

import type { Check, Job } from "../api/client";
import { checkLabels, stateLabels } from "../lib/format";

type Props =
  | { kind: "check"; value: Check["status"] }
  | { kind: "job"; value: Job["state"] };

export function StatusPill(props: Props) {
  if (props.kind === "check") {
    const Icon = props.value === "pass" ? CheckIcon : props.value === "fail" ? XCircle : AlertTriangle;
    return (
      <span className={`status-pill status-${props.value}`}>
        <Icon size={13} /> {checkLabels[props.value]}
      </span>
    );
  }
  const terminal = ["succeeded", "failed", "cancelled", "interrupted"].includes(props.value);
  return (
    <span className={`status-pill job-${props.value}`}>
      <CircleDot className={terminal ? "" : "pulse-dot"} size={13} /> {stateLabels[props.value]}
    </span>
  );
}

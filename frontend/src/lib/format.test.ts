import { countChecks, stateLabels } from "./format";

describe("中文状态格式化", () => {
  it("统计诊断状态且不丢失警告", () => {
    const counts = countChecks([
      { code: "a", title: "A", status: "pass", summary: "ok" },
      { code: "b", title: "B", status: "warning", summary: "warn" },
      { code: "c", title: "C", status: "pass", summary: "ok" },
    ]);

    expect(counts).toEqual({ pass: 2, warning: 1, fail: 0, info: 0 });
    expect(stateLabels.interrupted).toBe("已中断");
  });
});

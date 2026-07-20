export function RobotIllustration() {
  return (
    <div className="robot-illustration" aria-label="Mock SO-101 机械臂示意图">
      <div className="robot-glow" />
      <div className="robot-ground" />
      <div className="robot-base"><span /></div>
      <div className="robot-joint joint-one" />
      <div className="robot-arm arm-one" />
      <div className="robot-joint joint-two" />
      <div className="robot-arm arm-two" />
      <div className="robot-joint joint-three" />
      <div className="robot-wrist" />
      <div className="robot-gripper"><i /><i /></div>
      <div className="robot-signal signal-one" />
      <div className="robot-signal signal-two" />
      <span className="robot-label">安全模拟</span>
    </div>
  );
}

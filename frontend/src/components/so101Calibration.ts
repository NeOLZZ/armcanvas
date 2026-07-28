const encoderResolution = 4096;
const calibratedCenter = 2047;

function modulo(value: number, divisor: number): number {
  return ((value % divisor) + divisor) % divisor;
}

export function circularEncoderDelta(value: number, reference: number): number {
  return (
    modulo(value - reference + encoderResolution / 2, encoderResolution) -
    encoderResolution / 2
  );
}

export function rawJointRadians(
  value: number,
  reference: number,
  calibrated: boolean,
): number {
  const actualRaw = calibrated
    ? modulo(value + (reference - calibratedCenter), encoderResolution)
    : value;
  return (
    circularEncoderDelta(actualRaw, reference) *
    (Math.PI * 2 / encoderResolution)
  );
}

export function calibratedToActualRaw(
  value: number,
  reference: number,
): number {
  return modulo(value + (reference - calibratedCenter), encoderResolution);
}

export function rawToCalibrated(
  value: number,
  reference: number,
): number {
  return modulo(value - (reference - calibratedCenter), encoderResolution);
}

export function calibratedRange(
  endpointA: number,
  endpointB: number,
  reference: number,
): { min: number; max: number } {
  const convertedA = rawToCalibrated(endpointA, reference);
  const convertedB = rawToCalibrated(endpointB, reference);
  return {
    min: Math.min(convertedA, convertedB),
    max: Math.max(convertedA, convertedB),
  };
}

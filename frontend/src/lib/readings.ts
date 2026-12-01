export function parseReadings(text: string): number[] {
  return text.split(/[,،\s]+/).filter((value) => value !== "").map(Number);
}

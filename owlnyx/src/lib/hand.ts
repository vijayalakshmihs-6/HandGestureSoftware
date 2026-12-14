import type { LandmarkPayload } from '@/services/api';

/** Pairs of MediaPipe hand landmarks joined when drawing a hand. Matches HAND_CONNECTIONS in recognizer.py. */
export const HAND_CONNECTIONS: [number, number][] = [
  [0, 1], [1, 2], [2, 3], [3, 4],
  [0, 5], [5, 6], [6, 7], [7, 8],
  [5, 9], [9, 10], [10, 11], [11, 12],
  [9, 13], [13, 14], [14, 15], [15, 16],
  [13, 17], [0, 17], [17, 18], [18, 19], [19, 20],
];
export const FINGERTIPS = [4, 8, 12, 16, 20];

function median(values: number[]): number {
  const sorted = [...values].sort((a, b) => a - b);
  const middle = sorted.length >> 1;
  return sorted.length % 2 ? sorted[middle] : (sorted[middle - 1] + sorted[middle]) / 2;
}

/** The typical shape of recorded samples, fitted to a 0–1 box: the same as build_outline() in the backend. */
export function outlineFromSamples(samples: LandmarkPayload[]): number[][] {
  if (!samples.length) return [];
  const points = Array.from({ length: 21 }, (_, index) => [
    median(samples.map((sample) => sample.image[index][0] * sample.aspect)),
    median(samples.map((sample) => sample.image[index][1])),
  ]);
  const xs = points.map((p) => p[0]);
  const ys = points.map((p) => p[1]);
  const [minX, maxX, minY, maxY] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
  const extent = Math.max(maxX - minX, maxY - minY, 1e-6);
  const padX = (1 - (maxX - minX) / extent) / 2;
  const padY = (1 - (maxY - minY) / extent) / 2;
  return points.map(([x, y]) => [(x - minX) / extent + padX, (y - minY) / extent + padY]);
}

/** How much a set of samples moved, from 0 (perfectly still) upward; above ~0.08 the pose was not held. */
export function sampleSpread(samples: LandmarkPayload[]): number {
  if (samples.length < 2) return 0;
  const outlines = samples.map((sample) => outlineFromSamples([sample]));
  const typical = outlineFromSamples(samples);
  const distances = outlines.map(
    (outline) => outline.reduce((sum, [x, y], i) => sum + Math.hypot(x - typical[i][0], y - typical[i][1]), 0) / 21,
  );
  return median(distances);
}

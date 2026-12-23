// Turns the dimensions of robot.json into lines to draw: the dimension line beside the robot, a tick at each end, and lines back to what is measured.
import type { Point } from './framing.ts';

export interface Dimension {
  id: string;
  from_mm: number[];
  to_mm: number[];
}
export interface DimensionLine {
  id: string;
  /** Pairs of points. */
  segments: Point[];
  /** Ends of the line that carries the label. */
  ends: [Point, Point];
}

const AWAY = 60, PAST = 14, TICK = 11; // mm: distance from the robot, how far a line runs past its corner, half a tick

/** `box` is the space the robot takes, from its lowest to its highest corner. */
export function dimensionLines(dimensions: Dimension[], box: [Point, Point]): DimensionLine[] {
  const middle = [0, 1].map((i) => (box[0][i] + box[1][i]) / 2), half = [0, 1].map((i) => (box[1][i] - box[0][i]) / 2);
  return dimensions.map(({ id, from_mm, to_mm }) => {
    const [from, to] = [from_mm, to_mm] as unknown as [Point, Point];
    const along = [0, 1, 2].map((i) => Math.abs(to[i] - from[i])), axis = along.indexOf(Math.max(...along));
    // Which side of the robot the line is on: it moves away from that side. A line through the middle stays where it is
    const side = [0, 1].map((i) => {
      const at = i === axis ? 0 : ((from[i] + to[i]) / 2 - middle[i]) / half[i];
      return Math.abs(at) > 0.95 ? Math.sign(at) : 0;
    });
    const length = Math.hypot(...side) || 1;
    const move = (p: Point, by: number): Point => [p[0] + (side[0] / length) * by, p[1] + (side[1] / length) * by, p[2]];
    const ends: [Point, Point] = [move(from, side.some(Boolean) ? AWAY : 0), move(to, side.some(Boolean) ? AWAY : 0)];
    // A tick crosses the line at a right angle, level with the ground where it can be
    const across: Point = axis === 2 ? (side.some(Boolean) ? [-side[1] / length, side[0] / length, 0] : [0, 1, 0]) : axis === 0 ? [0, 1, 0] : [1, 0, 0];
    const tick = (p: Point): Point[] => [-1, 1].map((s): Point => [p[0] + s * TICK * across[0], p[1] + s * TICK * across[1], p[2]]);
    const back = side.some(Boolean) ? [from, move(from, AWAY + PAST), to, move(to, AWAY + PAST)] : [];
    return { id, ends, segments: [...ends, ...ends.flatMap(tick), ...back] };
  });
}

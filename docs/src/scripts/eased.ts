// A number that glides to its goal. Everything that moves in the 3D view is one of these, so the view knows when nothing moves and can stop drawing.
export class Eased {
  value: number;
  goal: number;
  /** Seconds in which about two thirds of the way are done. */
  readonly time: number;

  constructor(value: number, time = 0.09) {
    this.value = this.goal = value;
    this.time = time;
  }

  /** Moves on by `dt` seconds. Returns true while the goal is not reached. */
  step(dt: number): boolean {
    if (this.value === this.goal) return false;
    const left = (this.goal - this.value) * Math.exp(-dt / this.time);
    // Near enough for degrees, pixels and shares of one
    this.value = Math.abs(left) < 2e-4 * Math.max(1, Math.abs(this.goal)) ? this.goal : this.goal - left;
    return this.value !== this.goal;
  }

  set(value: number): void {
    this.value = this.goal = value;
  }
}

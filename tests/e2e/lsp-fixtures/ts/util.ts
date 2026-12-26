export interface Point {
  x: number;
  y: number;
}

/** Returns the point as text. */
export function describe(p: Point): string {
  return `${p.x},${p.y}`;
}

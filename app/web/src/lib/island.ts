// Islands are drawn from the data rather than hand-placed: a chemotype's area follows how many
// compounds it holds, so growing the cohort moves the map instead of leaving it to be redrawn.

const WOBBLE = [1.0, 0.86, 1.08, 0.9, 1.05, 0.88];

/** A closed, slightly irregular coastline through points on an ellipse of rx by ry. */
export function islandPath(cx: number, cy: number, rx: number, ry: number): string {
  const points = WOBBLE.map((w, i) => {
    const angle = (i / WOBBLE.length) * Math.PI * 2 - Math.PI / 2;
    return [cx + Math.cos(angle) * rx * w, cy + Math.sin(angle) * ry * w] as const;
  });
  const n = points.length;
  const at = (i: number) => points[((i % n) + n) % n];
  let d = `M${at(0)[0].toFixed(1)} ${at(0)[1].toFixed(1)}`;
  for (let i = 0; i < n; i++) {
    const [p0, p1, p2, p3] = [at(i - 1), at(i), at(i + 1), at(i + 2)];
    const c1 = [p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6];
    const c2 = [p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6];
    d += ` C${c1[0].toFixed(1)} ${c1[1].toFixed(1)}, ${c2[0].toFixed(1)} ${c2[1].toFixed(1)}, ${p2[0].toFixed(1)} ${p2[1].toFixed(1)}`;
  }
  return `${d} Z`;
}

/** Stable pseudo-random placement so a declined compound keeps its spot between renders. */
export function seaPosition(seed: string, width: number, height: number) {
  let hash = 0;
  for (let i = 0; i < seed.length; i++) hash = (hash * 31 + seed.charCodeAt(i)) | 0;
  const x = Math.abs(hash % 1000) / 1000;
  const y = Math.abs((hash >> 10) % 1000) / 1000;
  return { x: width * (0.12 + x * 0.76), y: height * (0.62 + y * 0.3) };
}

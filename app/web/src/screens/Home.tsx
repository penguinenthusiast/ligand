import { useEffect, useState } from "react";
import { getCoverage, type Coverage, type Screen } from "../lib/api";
import { islandPath, seaPosition } from "../lib/island";

// Four fixed anchorages. Only the size of each island is data: a chemotype's area follows the
// number of compounds it holds.
const SITES = [
  { cx: 268, cy: 196 },
  { cx: 742, cy: 134 },
  { cx: 966, cy: 372 },
  { cx: 368, cy: 444 },
];
const W = 1160;
const H = 560;

export default function Home({ screen }: { screen: Screen | null }) {
  const [coverage, setCoverage] = useState<Coverage | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    getCoverage().then(setCoverage, (e: Error) => setError(e.message));
  }, []);

  if (error) {
    return (
      <main className="wrap state">
        <div className="error">
          The coverage map could not be loaded. <span className="mono">{error}</span>
        </div>
      </main>
    );
  }
  if (!coverage) return <main className="wrap state">Reading the coverage map…</main>;

  const largest = Math.max(...coverage.chemotypes.map((c) => c.compounds));
  const placed = coverage.chemotypes.slice(0, SITES.length).map((chemotype, i) => {
    const scale = Math.sqrt(chemotype.compounds / largest);
    const rx = 62 + 108 * scale;
    return { chemotype, ...SITES[i], rx, ry: rx * 0.62 };
  });
  const adrift = (screen?.entries ?? []).filter(
    (entry) => entry.outcome === "analogues_only",
  );
  const { threshold, reach, pairs, cohort } = coverage;
  const pct = (part: number, whole: number) => `${(100 * part) / whole}%`;

  return (
    <main>
      <header className="hero wrap">
        <div className="eyebrow">Coverage map · what Ligand holds</div>
        <h1>
          {cohort.chemotypes === 4 ? "Four" : cohort.chemotypes} islands of chemistry. Ligand
          speaks for <em>{cohort.answerable === 3 ? "three" : cohort.answerable}</em>.
        </h1>
        <p className="lede">
          The gate that decides whether a compound gets a number is a{" "}
          {threshold.analogue_similarity.toFixed(2)} Tanimoto threshold. Of the{" "}
          {pairs.across.pairs.toLocaleString("en-GB")} pairs that cross from one chemotype to
          another, <span className="mono">{pairs.across.clearing === 0 ? "none" : pairs.across.clearing}</span>{" "}
          reaches it. So this is not a coastline you extend gradually — it is an archipelago, and
          coverage is a count of families.
        </p>
      </header>

      <div className="wrap">
        <div className="map">
          <svg
            viewBox={`0 0 ${W} ${H}`}
            role="img"
            aria-label={`A chart of chemical space. ${placed
              .map(
                (p) =>
                  `${p.chemotype.short}, ${p.chemotype.compounds} compounds, ${
                    p.chemotype.answerable ? "answerable" : "held out of training"
                  }`,
              )
              .join(". ")}.`}
          >
            <defs>
              <radialGradient id="lit" cx="50%" cy="42%" r="62%">
                <stop offset="0%" stopColor="#E7D9B6" />
                <stop offset="100%" stopColor="#C2B192" />
              </radialGradient>
            </defs>
            <rect width={W} height={H} fill="#092030" />
            <g stroke="#17425A" strokeWidth={1} fill="none" opacity={0.5}>
              {[70, 140, 210, 280, 350, 420, 490].map((y) => (
                <path key={y} d={`M0 ${y} H${W}`} />
              ))}
              {Array.from({ length: 11 }, (_, i) => 80 + i * 100).map((x) => (
                <path key={x} d={`M${x} 0 V${H}`} />
              ))}
            </g>

            {placed.map(({ chemotype, cx, cy, rx, ry }) => (
              <g key={chemotype.name} className="isle" style={{ animationDelay: `${cx % 7}s` }}>
                {chemotype.answerable && (
                  <ellipse
                    className="ring"
                    cx={cx}
                    cy={cy}
                    rx={rx * 1.42}
                    ry={ry * 1.42}
                    fill="none"
                    stroke="#3C6C84"
                    strokeWidth={1.25}
                  />
                )}
                <path
                  d={islandPath(cx, cy, rx, ry)}
                  fill={chemotype.answerable ? "url(#lit)" : "#15384A"}
                  stroke={chemotype.answerable ? "none" : "#2E5B72"}
                  strokeWidth={1.25}
                  strokeDasharray={chemotype.answerable ? undefined : "6 5"}
                />
                <text
                  x={cx}
                  y={cy - 4}
                  textAnchor="middle"
                  fill={chemotype.answerable ? "#2E2A1E" : "#8FB0C1"}
                  fontFamily="Inter, sans-serif"
                  fontSize={chemotype.short.length > 22 ? 14 : 16}
                  fontWeight={600}
                >
                  {chemotype.short}
                </text>
                <text
                  x={cx}
                  y={cy + 19}
                  textAnchor="middle"
                  fill={chemotype.answerable ? "#5C543F" : "#6E93A8"}
                  fontFamily="JetBrains Mono, monospace"
                  fontSize={12.5}
                >
                  {chemotype.compounds} {chemotype.answerable ? "measured" : "· held out"}
                </text>
              </g>
            ))}

            {adrift.map((entry) => {
              const { x, y } = seaPosition(entry.id, W, H);
              return (
                <g key={entry.id}>
                  <circle className="ping" cx={x} cy={y} r={7} fill="none" stroke="#E08A3C" strokeWidth={1.5} />
                  <circle cx={x} cy={y} r={6} fill="#E08A3C" />
                  <text
                    x={x}
                    y={y + 24}
                    textAnchor="middle"
                    fill="#E08A3C"
                    fontFamily="JetBrains Mono, monospace"
                    fontSize={12}
                  >
                    {entry.id}
                  </text>
                </g>
              );
            })}

            <g>
              <rect x={24} y={24} width={214} height={62} rx={7} fill="#0B2432" stroke="#27485A" />
              <text x={38} y={47} fill="#8CA6B4" fontFamily="JetBrains Mono, monospace" fontSize={10.5}>
                CONTOURS = TANIMOTO
              </text>
              <text x={38} y={68} fill="#EFE6D4" fontFamily="JetBrains Mono, monospace" fontSize={12}>
                {threshold.analogue_similarity.toFixed(2)} shoreline
              </text>
            </g>
          </svg>
          <div className="map-foot">
            <span className="key">
              <span className="sw" style={{ background: "var(--land)" }} />
              answerable chemotype
            </span>
            <span className="key">
              <span className="sw" style={{ background: "#15384A", border: "1px dashed #2E5B72" }} />
              held out of training
            </span>
            {adrift.length > 0 && (
              <span className="key">
                <span className="sw" style={{ background: "var(--amber)" }} />
                {adrift.length} compound{adrift.length === 1 ? "" : "s"} from your screen, in open water
              </span>
            )}
            <span className="key mono" style={{ marginLeft: "auto", color: "var(--muted)" }}>
              frozen {threshold.frozen_on} · sha-256 manifest
            </span>
          </div>
        </div>

        <div className="stats">
          <div className="stat">
            <div className="stat-n">{cohort.compounds}</div>
            <div className="stat-l">
              analogues measured under one protocol, across {cohort.chemotypes} chemotypes
            </div>
          </div>
          <div className="stat">
            <div className="stat-n">{cohort.answerable}</div>
            <div className="stat-l">chemotypes the gate can answer for today</div>
          </div>
          <div className="stat">
            <div className="stat-n">{threshold.analogue_similarity.toFixed(2)}</div>
            <div className="stat-l">Tanimoto shoreline, frozen before any test compound was scored</div>
          </div>
          <div className="stat">
            <div className="stat-n">{cohort.source_reviewed}</div>
            <div className="stat-l">source-reviewed analogues the gate is calibrated on</div>
          </div>
        </div>
      </div>

      <section className="sec wrap">
        <div className="eyebrow">The holdings</div>
        <h2>Each island is a chemotype, and the count is compounds actually measured</h2>
        <p className="intro">
          Not compounds scraped. Every row passed a structural audit and a source review, and{" "}
          {threshold.measured_failures} of them are measurements of failure — inactive up to 10 µM —
          kept as bounds and never averaged into anything.
        </p>
        <div className="islands">
          {coverage.chemotypes.map((chemotype) => (
            <div className={chemotype.answerable ? "isl" : "isl held"} key={chemotype.name}>
              <div className="isl-top">
                <span className="isl-name">{chemotype.short}</span>
                <span className="isl-n">{chemotype.compounds}</span>
              </div>
              <span className={chemotype.answerable ? "tag yes" : "tag no"}>
                {chemotype.answerable ? "answerable" : "held out"}
              </span>
              <span className="isl-note">
                {chemotype.exact} exact value{chemotype.exact === 1 ? "" : "s"}
                {chemotype.censored > 0
                  ? ` and ${chemotype.censored} measured as inactive up to 10 µM`
                  : ", no bounds"}
                . Nearest analogue inside it runs {chemotype.nearest_in_series.min.toFixed(3)} to{" "}
                {chemotype.nearest_in_series.max.toFixed(3)}, median{" "}
                {chemotype.nearest_in_series.median.toFixed(3)}.
                {chemotype.answerable
                  ? ""
                  : " Admitted on the laboratory's documented protocol, with no publication compound number, so it stays out of the training cohort."}
              </span>
            </div>
          ))}
        </div>
      </section>

      <section className="sec wrap">
        <div className="eyebrow">Why the threshold is a membership test</div>
        <h2>
          {threshold.analogue_similarity.toFixed(2)} does not measure closeness. It measures which
          island you are standing on.
        </h2>
        <p className="intro">
          The obvious reading is a dial: raise the threshold, trade coverage for accuracy. The
          pairwise distances say otherwise. Inside a chemotype almost everything clears the line;
          across chemotypes nothing comes near it. There is no middle for the dial to sit in.
        </p>
        <div className="shore">
          <div className="shore-card">
            <div className="eyebrow">Inside its own chemotype</div>
            <div className="big serif">
              {reach.inside.clearing} of {reach.inside.of}
            </div>
            <div className="bar">
              <span style={{ width: pct(reach.inside.clearing, reach.inside.of) }} />
            </div>
            <div className="isl-note">
              compounds whose nearest analogue in their own family clears the threshold.
            </div>
          </div>
          <div className="shore-card">
            <div className="eyebrow">Across chemotypes</div>
            <div className="big serif">
              {reach.outside.clearing} of {pairs.across.pairs.toLocaleString("en-GB")}
            </div>
            <div className="bar none">
              <span style={{ width: pct(Math.max(pairs.across.clearing, 6), pairs.across.pairs) }} />
            </div>
            <div className="isl-note">
              cross-series pairs clear it. The furthest any of them reaches is{" "}
              {pairs.across.max.toFixed(3)}, well short of {threshold.analogue_similarity.toFixed(2)}.
            </div>
          </div>
          <div className="shore-card">
            <div className="eyebrow">Within a series</div>
            <div className="big serif">
              {pairs.within.clearing} of {pairs.within.pairs}
            </div>
            <div className="bar">
              <span style={{ width: pct(pairs.within.clearing, pairs.within.pairs) }} />
            </div>
            <div className="isl-note">
              same-series pairs clear it, median {pairs.within.median.toFixed(3)} against{" "}
              {pairs.across.median.toFixed(3)} across.
            </div>
          </div>
        </div>
      </section>

      <section className="sec wrap">
        <div className="eyebrow">The promise, stated before you ask anything</div>
        <div className="promise">
          <h2>What Ligand promises</h2>
          <p>{coverage.promise}</p>
        </div>
        <p className="intro" style={{ marginTop: 18 }}>
          Every clause of that sentence is a measurement rather than a posture, and each is checked
          by a test that fails the build if the claim stops being true.
        </p>
      </section>

      <footer className="foot">
        <span className="mono">
          {cohort.compounds} analogues · {cohort.chemotypes} chemotypes · 1 protocol
        </span>
        <span>
          Measured alongside, but not chemotypes:{" "}
          {cohort.alongside.map((group) => `${group.name} (${group.compounds})`).join(", ")}.
        </span>
        <a href="#/screen">Screen a spreadsheet →</a>
      </footer>
    </main>
  );
}

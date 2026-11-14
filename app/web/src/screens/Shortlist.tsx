import { useMemo, useState } from "react";
import { hasAnalogue, type Entry, type Screen } from "../lib/api";
import { OUTCOME_LABEL, ORDER, headline, nanomolar, plainReason } from "../lib/format";

export default function Shortlist({ screen }: { screen: Screen | null }) {
  const [selected, setSelected] = useState<string | null>(null);

  const grouped = useMemo(() => {
    if (!screen) return [];
    return ORDER.map((outcome) => ({
      outcome,
      items: screen.entries.filter((entry) => entry.outcome === outcome),
    })).filter((group) => group.items.length > 0);
  }, [screen]);

  // Several rows can share a figure, because an estimate is a measured analogue's own value. That
  // is a limit of the method and is worth naming rather than hiding.
  const shared = useMemo(() => {
    if (!screen) return [];
    const byAnalogue = new Map<string, string[]>();
    for (const entry of screen.entries) {
      if (entry.outcome !== "estimate") continue;
      byAnalogue.set(entry.nearest_analogue, [
        ...(byAnalogue.get(entry.nearest_analogue) ?? []),
        entry.id,
      ]);
    }
    return [...byAnalogue.entries()].filter(([, ids]) => ids.length > 1);
  }, [screen]);

  if (!screen) {
    return (
      <main className="wrap state">
        <div className="eyebrow">Shortlist</div>
        <h1 style={{ fontFamily: "var(--serif)", fontWeight: 400, fontSize: 40, margin: "12px 0 0" }}>
          Nothing screened yet
        </h1>
        <p className="lede">
          Screen a spreadsheet and the shortlist appears here: what Ligand can stand behind at the
          top, and everything it cannot underneath, with the evidence attached.
        </p>
        <p style={{ marginTop: 22 }}>
          <a href="#/screen">Screen a spreadsheet →</a>
        </p>
      </main>
    );
  }

  const chosen = screen.entries.find((entry) => entry.id === selected) ?? screen.entries[0];
  const answered = screen.counts.estimate ?? 0;
  const declined = screen.rows - answered;

  const download = () => {
    const url = URL.createObjectURL(new Blob([screen.csv], { type: "text/csv" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = screen.filename.replace(/\.csv$/i, "") + "-shortlist.csv";
    link.click();
    URL.revokeObjectURL(url);
  };

  return (
    <main>
      <header className="hero wrap">
        <div className="eyebrow">Shortlist · step two of two</div>
        <h1>
          {answered} number{answered === 1 ? "" : "s"}, and {declined} reason
          {declined === 1 ? "" : "s"} there is <em>no</em> number.
        </h1>
        <p className="lede">
          Ordered so that what Ligand can stand behind comes first, and everything it cannot stays
          visible underneath rather than disappearing. Every estimate names the measured compound
          it was borrowed from, how far away that compound is, and the paper it came from.
        </p>
      </header>

      <div className="wrap">
        <div className="split">
          <div className="list">
            {grouped.map((group) => (
              <div key={group.outcome}>
                <div className="group">
                  <span className="g-name">{OUTCOME_LABEL[group.outcome]}</span>
                  <span className="g-n">
                    {group.items.length} of {screen.rows}
                  </span>
                </div>
                {group.items.map((entry, i) => (
                  <button
                    type="button"
                    key={entry.id}
                    className={entry.id === chosen.id ? "item sel" : "item"}
                    style={{ animationDelay: `${Math.min(i * 36, 500)}ms` }}
                    onClick={() => setSelected(entry.id)}
                    aria-pressed={entry.id === chosen.id}
                  >
                    <span className="rank">
                      {entry.outcome === "estimate" ? entry.rank : "—"}
                    </span>
                    <span>
                      <span className="i-id">{entry.id}</span>
                      <span className="i-sub">{plainReason(entry)}</span>
                    </span>
                    <span
                      className={
                        "i-val " +
                        (entry.outcome === "estimate"
                          ? "amber"
                          : entry.outcome === "failed"
                            ? "fail"
                            : "quiet")
                      }
                    >
                      {headline(entry)}
                      {hasAnalogue(entry) && <small>Tanimoto {entry.tanimoto.toFixed(2)}</small>}
                    </span>
                  </button>
                ))}
              </div>
            ))}
          </div>

          <Inspector entry={chosen} />
        </div>

        <p style={{ marginTop: 18 }}>
          <button className="action quiet" onClick={download}>
            Download the shortlist CSV
          </button>
          <span style={{ fontSize: 12.5, color: "var(--muted)", marginLeft: 14 }}>
            the same bytes the command line writes, refusals and all
          </span>
        </p>

        {shared.length > 0 && (
          <section className="sec">
            <div className="eyebrow">Where the method runs out</div>
            <div className="caveat">
              <div className="eyebrow" style={{ color: "var(--amber)" }}>
                THE LIMIT OF A NEAREST-ANALOGUE ESTIMATE
              </div>
              <h3>
                {shared[0][1].length} rows share one figure, and that is not a bug
              </h3>
              <p>
                {shared.map(([analogue, ids]) => `${ids.join(", ")} all borrow from ${analogue}`)
                  .join("; ")}
                . Within a family the method has no resolution to offer: it is placing each
                compound next to a measurement, not predicting its chemistry. Jittering the
                figures or widening them into a range would hide the duplication and would be a
                cosmetic lie about how the number was made.
              </p>
              <p>
                So the honest framing is the one the retrospective uses. A scientist does not need
                an accurate potency, they need the right compounds at the top. Inside a chemotype
                Ligand holds, the order it produces is{" "}
                <strong>informative rather than reliable</strong>.
              </p>
            </div>
          </section>
        )}
      </div>

      <footer className="foot">
        <span className="mono">
          {screen.rows} rows in · {answered} answered · {declined} declined with evidence
        </span>
        <span>Gate threshold frozen before this screen was run.</span>
        <a href="#/">Back to the map</a>
      </footer>
    </main>
  );
}

function Inspector({ entry }: { entry: Entry }) {
  const links: { k: string; v: string }[] = [
    { k: "YOUR COMPOUND", v: `${entry.id}, read from the structure column` },
  ];

  if (hasAnalogue(entry)) {
    links.push({
      k: "NEAREST MEASURED",
      v: `${entry.nearest_analogue} at Tanimoto ${entry.tanimoto.toFixed(4)}`,
    });
  }
  if (entry.outcome === "estimate") {
    links.push({ k: "ITS MEASUREMENT", v: `${nanomolar(entry.estimate_nm)}, an exact value rather than a bound` });
    links.push({ k: "CHEMOTYPE", v: entry.chemotype });
  } else if (entry.outcome === "below_measured_range") {
    links.push({ k: "ITS MEASUREMENT", v: "a bound, not a value: inactive up to the limit tested" });
  }
  links.push({ k: "ONE PROTOCOL", v: "the same assay context as every compound in the cohort" });
  if (hasAnalogue(entry) && entry.citations.length > 0) {
    links.push({ k: "SOURCE", v: entry.citations.join(", ") });
  }

  const plain = entry.outcome !== "estimate";

  return (
    <aside className={plain ? "insp plain" : "insp"} aria-label={`Provenance for ${entry.id}`}>
      <div className="insp-head">
        <div className="eyebrow" style={{ color: plain ? "var(--muted)" : "#B9893F" }}>
          {entry.outcome === "estimate" ? `Rank ${entry.rank} · ` : ""}
          {entry.id}
        </div>
        <div className="insp-val">{headline(entry)}</div>
        <div style={{ fontSize: 12.5, color: plain ? "var(--body)" : "#D8C3A4", marginTop: 7 }}>
          {OUTCOME_LABEL[entry.outcome].toLowerCase()}
        </div>
      </div>
      <div className="insp-body">
        {links.map((link, i) => (
          <div className="link" key={link.k}>
            <span className="spine">
              <span className="node" />
              {i < links.length - 1 && <span className="wire" />}
            </span>
            <span className="txt">
              <span className="k">{link.k}</span>
              <span className="v">{link.v}</span>
            </span>
          </div>
        ))}
        <p style={{ margin: "4px 0 0", fontSize: 13, lineHeight: 1.55, color: plain ? "var(--body)" : "#D8C3A4" }}>
          {entry.outcome === "estimate"
            ? "The estimate is that analogue's measurement. Ligand is not modelling the difference between the two structures — it is telling you the closest thing it has ever measured, and exactly how close that is."
            : entry.note || plainReason(entry)}
        </p>
      </div>
    </aside>
  );
}

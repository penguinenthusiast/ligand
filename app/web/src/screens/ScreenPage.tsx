import { useCallback, useRef, useState } from "react";
import { IS_FIXTURES, getExample, postScreen, type Entry, type Screen } from "../lib/api";
import { OUTCOME_COLOR, OUTCOME_LABEL, OUTCOME_NOTE, ORDER, headline, plainReason } from "../lib/format";

type Props = {
  screen: Screen | null;
  onScreened: (result: Screen) => void;
  go: (route: "home" | "screen" | "shortlist") => void;
};

export default function ScreenPage({ screen, onScreened, go }: Props) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [over, setOver] = useState(false);
  const input = useRef<HTMLInputElement>(null);

  const send = useCallback(
    async (file: File | Blob, filename: string) => {
      setBusy(true);
      setError(null);
      try {
        onScreened(await postScreen(file, filename));
      } catch (e) {
        setError(e instanceof Error ? e.message : String(e));
      } finally {
        setBusy(false);
      }
    },
    [onScreened],
  );

  const loadExample = useCallback(async () => {
    setBusy(true);
    setError(null);
    try {
      if (IS_FIXTURES) {
        await send(new Blob([], { type: "text/csv" }), "example-screen.csv");
        return;
      }
      const text = await getExample();
      await send(new Blob([text], { type: "text/csv" }), "example-screen.csv");
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      setBusy(false);
    }
  }, [send]);

  return (
    <main>
      <header className="hero wrap">
        <div className="eyebrow">Screen · step one of two</div>
        <h1>
          Hand it the spreadsheet you <em>actually</em> have.
        </h1>
        <p className="lede">
          Not a cleaned file. Ligand finds the structure column itself and tells you which one it
          used, and it will stop rather than guess. A row it cannot read is reported with its
          reason instead of being dropped from the count.
        </p>
      </header>

      <div className="wrap">
        <div
          className={over ? "drop over" : "drop"}
          onDragOver={(e) => {
            e.preventDefault();
            setOver(true);
          }}
          onDragLeave={() => setOver(false)}
          onDrop={(e) => {
            e.preventDefault();
            setOver(false);
            if (IS_FIXTURES) return;
            const file = e.dataTransfer.files[0];
            if (file) void send(file, file.name);
          }}
        >
          <div style={{ flex: 1, minWidth: 220 }}>
            {IS_FIXTURES ? (
              <p>
                This is a published copy of the three screens with no server behind it, so your
                own spreadsheet cannot be screened here — the chemistry runs in Python. What
                follows is the real, frozen answer for the bundled example.
              </p>
            ) : (
              <p>
                Drop a CSV here, or choose one. The file is read in memory and never written to
                disk — an unpublished structure does not become something Ligand keeps.
              </p>
            )}
          </div>
          {!IS_FIXTURES && (
            <label className="action" style={{ display: "inline-flex", alignItems: "center" }}>
              Choose a CSV
              <input
                ref={input}
                type="file"
                accept=".csv,text/csv"
                style={{ display: "none" }}
                onChange={(e) => {
                  const file = e.target.files?.[0];
                  if (file) void send(file, file.name);
                  e.target.value = "";
                }}
              />
            </label>
          )}
          <button className="action quiet" onClick={loadExample} disabled={busy}>
            {busy ? "Screening\u2026" : IS_FIXTURES ? "Show the example screen" : "Use the bundled example"}
          </button>
        </div>

        {error && (
          <div className="error" style={{ marginTop: 16 }}>
            <strong>Ligand stopped rather than guess.</strong>
            <div className="mono" style={{ marginTop: 8, fontSize: 13 }}>
              {error}
            </div>
          </div>
        )}

        {screen && !error && <Result screen={screen} go={go} />}
      </div>

      <footer className="foot">
        <span className="mono">
          {screen ? `${screen.filename} · ${screen.rows} rows` : "nothing screened yet"}
        </span>
        <span>Column detection and every failure reason are covered by tests that fail on bad input.</span>
      </footer>
    </main>
  );
}

function Result({ screen, go }: { screen: Screen; go: Props["go"] }) {
  const { columns, entries, counts } = screen;
  const answered = counts.estimate ?? 0;

  return (
    <>
      <div className="file-grid">
        <div className="panel">
          <div className="panel-head">
            <span className="mono" style={{ fontSize: 14 }}>
              {screen.filename}
            </span>
            <span className="mono" style={{ fontSize: 11.5, color: "var(--muted)" }}>
              {screen.rows} rows · {answered} answered
            </span>
          </div>
          <div className="panel-body">
            <div className="detect-row">
              <span className="detect-k">STRUCTURES</span>
              <span className="detect-v">
                read from <b>'{columns.structure}'</b> — the header contains a word Ligand
                recognises.
              </span>
            </div>
            <div className="detect-row">
              <span className="detect-k">IDENTIFIERS</span>
              <span className="detect-v">
                {columns.identifier ? (
                  <>
                    read from <b>'{columns.identifier}'</b>, so every row keeps the name you gave
                    it.
                  </>
                ) : (
                  <>no obvious identifier column, so rows are numbered in file order.</>
                )}
              </span>
            </div>
            <p className="detect-v" style={{ margin: "2px 0 0" }}>
              A guessed column would make everything downstream correct about the wrong thing,
              which is the same reason a compound name is never resolved into a structure.
            </p>
          </div>
        </div>

        <div className="panel">
          <div className="panel-head">
            <span style={{ fontSize: 14.5, fontWeight: 500 }}>The four endings</span>
          </div>
          <div className="panel-body" style={{ paddingTop: 10 }}>
            {ORDER.filter((outcome) => counts[outcome]).map((outcome) => (
              <div className="detect-row" key={outcome}>
                <span className="dot" style={{ background: OUTCOME_COLOR[outcome], marginTop: 6 }} />
                <span className="detect-v">
                  <b style={{ fontFamily: "var(--sans)", fontSize: 13.5 }}>
                    {counts[outcome]} · {OUTCOME_LABEL[outcome]}
                  </b>
                  <br />
                  {OUTCOME_NOTE[outcome]}
                </span>
              </div>
            ))}
            <button className="action" style={{ marginTop: 6 }} onClick={() => go("shortlist")}>
              See the shortlist →
            </button>
          </div>
        </div>
      </div>

      <section className="sec">
        <div className="eyebrow">Row by row, in file order</div>
        <h2 style={{ fontFamily: "var(--serif)", fontWeight: 400, fontSize: 30, margin: "10px 0 0" }}>
          Each row lands somewhere, and the landing is the answer
        </h2>
        <div className="rows">
          {[...entries]
            .sort((a, b) => a.source_index - b.source_index)
            .map((entry, i) => (
              <Row key={entry.id} entry={entry} index={i} />
            ))}
        </div>
      </section>
    </>
  );
}

function Row({ entry, index }: { entry: Entry; index: number }) {
  return (
    <div
      className={entry.outcome === "estimate" ? "row" : "row dim"}
      style={{ animationDelay: `${Math.min(index * 32, 600)}ms` }}
    >
      <span className="row-id">{entry.id}</span>
      <span className="row-say">{plainReason(entry)}</span>
      <span className="row-right">
        {entry.outcome !== "failed" && (
          <span className="tan">{entry.tanimoto.toFixed(2)}</span>
        )}
        <span
          className="val"
          style={{
            color:
              entry.outcome === "estimate"
                ? "var(--amber)"
                : entry.outcome === "failed"
                  ? "#b98671"
                  : "#9db6c4",
          }}
        >
          {headline(entry)}
        </span>
        <span className="dot" style={{ background: OUTCOME_COLOR[entry.outcome] }} />
      </span>
    </div>
  );
}

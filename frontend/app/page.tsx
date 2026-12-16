"use client";

import { useEffect, useState } from "react";
import { DocRecord, DocSummary, addDocument, extract, getText, listDocuments, review } from "@/lib/api";

const show = (v: unknown) => (v === null || v === undefined ? "—" : JSON.stringify(v));

export default function Home() {
  const [docs, setDocs] = useState<DocSummary[]>([]);
  const [active, setActive] = useState<string>("");
  const [text, setText] = useState("");
  const [record, setRecord] = useState<DocRecord | null>(null);
  const [edits, setEdits] = useState<Record<string, string>>({});
  const [confirm, setConfirm] = useState<string[]>([]);
  const [reviewer, setReviewer] = useState("reviewer");
  const [note, setNote] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [pasteName, setPasteName] = useState("");
  const [pasteText, setPasteText] = useState("");

  const refresh = () => listDocuments().then(setDocs).catch((e) => setError(String(e.message ?? e)));
  useEffect(() => {
    refresh();
  }, []);

  async function open(id: string) {
    setActive(id);
    setError("");
    setEdits({});
    setConfirm([]);
    setBusy(true);
    try {
      setText((await getText(id)).text);
      setRecord(await extract(id));
      refresh();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }

  async function paste() {
    setError("");
    setBusy(true);
    try {
      const rec = await addDocument(pasteName.trim(), pasteText);
      setActive(rec.doc_id);
      setText(pasteText);
      setRecord(rec);
      setEdits({});
      setConfirm([]);
      refresh();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }

  async function submit(approve: boolean) {
    if (!record) return;
    setError("");
    const corrections: Record<string, unknown> = {};
    try {
      for (const [k, raw] of Object.entries(edits)) if (raw.trim()) corrections[k] = JSON.parse(raw);
    } catch {
      setError("A correction is not valid JSON, for example {\"value\": 20, \"unit\": \"mg\"} or \"oral\".");
      return;
    }
    setBusy(true);
    try {
      setRecord(await review(record.doc_id, { reviewer, corrections, confirm, approve, note }));
      setEdits({});
      setConfirm([]);
      refresh();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <h1>Review extracted drug labels</h1>
      <p className="muted">
        Pick a fictional sample label. Fields with low confidence or a failed check are highlighted. Confirm or
        correct each one, then approve. Every correction is kept with who made it and when.
      </p>
      <details className="small">
        <summary>Paste your own label (kept in memory only)</summary>
        <div className="review">
          <input value={pasteName} onChange={(e) => setPasteName(e.target.value)} placeholder="Name (letters, digits, - or _)" />
          <button className="revise" onClick={paste} disabled={busy || !pasteName.trim() || pasteText.length < 20}>
            Extract
          </button>
        </div>
        <textarea
          value={pasteText}
          onChange={(e) => setPasteText(e.target.value)}
          rows={8}
          style={{ width: "100%", marginTop: 8, fontFamily: "monospace" }}
          placeholder={"Product name: ...\nStrength: 10 mg\n...\n1 INDICATIONS AND USAGE\n..."}
        />
      </details>
      {error && <p className="error">{error}</p>}
      <div className="layout">
        <div className="doclist">
          {docs.map((d) => (
            <button key={d.doc_id} className={d.doc_id === active ? "active" : ""} onClick={() => open(d.doc_id)} disabled={busy}>
              {d.doc_id}
              <br />
              <span className={`status ${d.status}`}>{d.status.replace("_", " ")}</span>
            </button>
          ))}
        </div>
        <div>
          {!record && <p className="muted">Nothing open yet.</p>}
          {record && (
            <section className={`panel ${record.status === "approved" ? "published" : ""}`}>
              <span className="badge">
                {record.doc_id} · {record.status.replace("_", " ")} · extractor: {record.extractor}
              </span>
              <pre className="doc">{text}</pre>
              <table>
                <thead>
                  <tr>
                    <th>Field</th>
                    <th>Value</th>
                    <th>Conf.</th>
                    <th>Review</th>
                  </tr>
                </thead>
                <tbody>
                  {Object.entries(record.fields).map(([k, f]) => {
                    const flagged = record.needs_review.includes(k);
                    const open = flagged && !record.confirmed.includes(k) && !record.corrections.some((c) => c.field === k);
                    return (
                      <tr key={k} className={open ? "flag" : ""}>
                        <td>{k}</td>
                        <td>
                          <code>{show(f.value)}</code>
                          {f.issues.length > 0 && <div className="issues">{f.issues.join("; ")}</div>}
                        </td>
                        <td>{f.confidence.toFixed(2)}</td>
                        <td>
                          {record.status !== "approved" && (
                            <>
                              {flagged && (
                                <label className="small">
                                  <input
                                    type="checkbox"
                                    checked={confirm.includes(k)}
                                    onChange={(e) =>
                                      setConfirm(e.target.checked ? [...confirm, k] : confirm.filter((x) => x !== k))
                                    }
                                  />{" "}
                                  looks right
                                </label>
                              )}
                              <input
                                type="text"
                                placeholder="correct (JSON)"
                                value={edits[k] ?? ""}
                                onChange={(e) => setEdits({ ...edits, [k]: e.target.value })}
                              />
                            </>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
              {record.status !== "approved" && (
                <div className="review">
                  <input value={reviewer} onChange={(e) => setReviewer(e.target.value)} placeholder="Your name" />
                  <input value={note} onChange={(e) => setNote(e.target.value)} placeholder="Note (optional)" />
                  <button className="revise" onClick={() => submit(false)} disabled={busy}>
                    Save
                  </button>
                  <button className="approve" onClick={() => submit(true)} disabled={busy}>
                    Approve
                  </button>
                </div>
              )}
              {record.corrections.length > 0 && (
                <div className="trace">
                  <strong>Audit trail</strong>
                  <ul>
                    {record.corrections.map((c, i) => (
                      <li key={i}>
                        {c.at} · {c.reviewer} changed <code>{c.field}</code> from <code>{show(c.old)}</code> to{" "}
                        <code>{show(c.new)}</code>
                        {c.note && ` (${c.note})`}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </section>
          )}
        </div>
      </div>
    </>
  );
}

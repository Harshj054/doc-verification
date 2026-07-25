/* Document upload.
 *
 * Each file is hashed and pinned to IPFS by the backend as it arrives, so the
 * per-file status here reflects real work, not a progress animation. A pin can
 * fail without losing the document — the row then offers a retry.
 */
import { useRef, useState } from "react";
import { api } from "../api/client";

const DOC_TYPES = [
  { value: "", label: "Type not stated" },
  { value: "caste_certificate", label: "Caste / tribe certificate" },
  { value: "validity_certificate", label: "Validity certificate" },
  { value: "school_leaving_record", label: "School leaving record" },
  { value: "identity_document", label: "Identity document" },
  { value: "affidavit", label: "Affidavit" },
  { value: "application_form", label: "Application form" },
  { value: "other", label: "Other" },
];

const ACCEPT = ".jpg,.jpeg,.png,.tif,.tiff,.webp,.pdf";
const MAX_MB = 50;

type Status = "pending" | "uploading" | "done" | "error";

interface Item {
  key: number;
  file: File;
  declaredType: string;
  status: Status;
  error?: string;
  cid?: string | null;
}

export default function DocumentUpload({
  caseId,
  onUploaded,
}: {
  caseId: string;
  onUploaded: () => void | Promise<void>;
}) {
  const [items, setItems] = useState<Item[]>([]);
  const [dragging, setDragging] = useState(false);
  const [busy, setBusy] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  const addFiles = (files: FileList | null) => {
    if (!files) return;
    const next: Item[] = [];
    for (const file of Array.from(files)) {
      if (file.size > MAX_MB * 1024 * 1024) {
        next.push({
          key: Date.now() + next.length,
          file,
          declaredType: "",
          status: "error",
          error: `Larger than ${MAX_MB} MB`,
        });
        continue;
      }
      next.push({
        key: Date.now() + next.length,
        file,
        declaredType: guessType(file.name),
        status: "pending",
      });
    }
    setItems((prev) => [...prev, ...next]);
  };

  const update = (key: number, patch: Partial<Item>) =>
    setItems((prev) => prev.map((i) => (i.key === key ? { ...i, ...patch } : i)));

  const uploadAll = async () => {
    setBusy(true);
    for (const item of items) {
      if (item.status === "done" || item.status === "error") continue;
      update(item.key, { status: "uploading", error: undefined });
      try {
        const doc = await api.uploadDocument(
          caseId,
          item.file,
          item.declaredType || undefined,
        );
        update(item.key, { status: "done", cid: doc.cid });
      } catch (e) {
        update(item.key, { status: "error", error: (e as Error).message });
      }
    }
    setBusy(false);
    await onUploaded();
  };

  const pending = items.filter((i) => i.status === "pending").length;

  return (
    <>
      <div
        className={`dropzone ${dragging ? "dragging" : ""}`}
        onClick={() => inputRef.current?.click()}
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          addFiles(e.dataTransfer.files);
        }}
        role="button"
        tabIndex={0}
        onKeyDown={(e) => {
          if (e.key === "Enter" || e.key === " ") inputRef.current?.click();
        }}
      >
        <strong>Drop scanned documents here, or click to choose</strong>
        <span>
          JPEG, PNG, TIFF, WebP or PDF · up to {MAX_MB} MB each · multiple files at once
        </span>
        <input
          ref={inputRef}
          type="file"
          multiple
          accept={ACCEPT}
          hidden
          onChange={(e) => {
            addFiles(e.target.files);
            e.target.value = "";
          }}
        />
      </div>

      {items.length > 0 && (
        <>
          <ul className="upload-list">
            {items.map((i) => (
              <li key={i.key}>
                <span className="name" title={i.file.name}>
                  {i.file.name}{" "}
                  <span style={{ color: "var(--grey)" }}>
                    ({(i.file.size / 1024).toFixed(0)} KB)
                  </span>
                </span>

                {i.status === "pending" ? (
                  <select
                    value={i.declaredType}
                    onChange={(e) => update(i.key, { declaredType: e.target.value })}
                    style={{ width: 210 }}
                    aria-label="Document type"
                  >
                    {DOC_TYPES.map((t) => (
                      <option key={t.value} value={t.value}>
                        {t.label}
                      </option>
                    ))}
                  </select>
                ) : (
                  <span style={{ color: "var(--grey)", fontSize: 13 }}>
                    {DOC_TYPES.find((t) => t.value === i.declaredType)?.label ?? "—"}
                  </span>
                )}

                <StatusChip item={i} />

                {i.error && <span className="err">{i.error}</span>}
              </li>
            ))}
          </ul>

          <div className="btn-row" style={{ marginTop: 14 }}>
            <button
              className="btn primary"
              disabled={busy || pending === 0}
              onClick={uploadAll}
            >
              {busy
                ? "Uploading…"
                : `Upload ${pending} document${pending === 1 ? "" : "s"}`}
            </button>
            <button
              className="btn"
              disabled={busy}
              onClick={() => setItems([])}
            >
              Clear list
            </button>
          </div>
        </>
      )}
    </>
  );
}

function StatusChip({ item }: { item: Item }) {
  switch (item.status) {
    case "pending":
      return <span className="chip neutral">ready</span>;
    case "uploading":
      return <span className="chip medium">uploading…</span>;
    case "done":
      return item.cid ? (
        <span className="chip low" title={item.cid}>
          pinned
        </span>
      ) : (
        <span className="chip medium" title="Stored and hashed, but not pinned to IPFS">
          stored, unpinned
        </span>
      );
    case "error":
      return <span className="chip high">failed</span>;
  }
}

/** Best-effort guess from the filename so the officer usually doesn't have to pick. */
function guessType(filename: string): string {
  const n = filename.toLowerCase();
  if (n.includes("school") || n.includes("leaving")) return "school_leaving_record";
  if (n.includes("validity")) return "validity_certificate";
  if (n.includes("caste") || n.includes("tribe")) return "caste_certificate";
  if (n.includes("aadhaar") || n.includes("aadhar") || n.includes("pan") || n.includes("id"))
    return "identity_document";
  if (n.includes("affidavit")) return "affidavit";
  if (n.includes("application") || n.includes("form")) return "application_form";
  return "";
}

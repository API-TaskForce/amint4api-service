import { useMutation, useQueryClient } from "@tanstack/react-query";
import { type DragEvent, useState } from "react";
import { useNavigate } from "react-router";
import { api, data } from "../api/client";
import { Icon } from "../components/icons";
import { ErrorNote, Field, Modal } from "../components/ui";

const MAX = 1_000_000;

/** A YAML file, dropped or chosen, or its text written by hand. */
export function FileText({ value, onChange }: { value: string; onChange: (text: string) => void }) {
  const [over, setOver] = useState(false);
  const [problem, setProblem] = useState("");
  const take = async (file: File | undefined) => {
    if (!file) return;
    setProblem(file.size > MAX ? "The file is too large. A Datasheet can have up to 1 MB." : "");
    if (file.size <= MAX) onChange(await file.text());
  };
  const drop = (e: DragEvent) => {
    e.preventDefault();
    setOver(false);
    void take(e.dataTransfer.files[0]);
  };
  return (
    <>
      <label
        onDragOver={(e) => {
          e.preventDefault();
          setOver(true);
        }}
        onDragLeave={() => setOver(false)}
        onDrop={drop}
        className={`has-focus-visible:outline-mint mb-3 flex min-h-28 cursor-pointer flex-col items-center justify-center gap-1.5 rounded-2xl border-2 border-dashed p-5 text-center has-focus-visible:outline-3 ${over ? "border-mint bg-pale" : "border-line"}`}
      >
        <Icon name="upload" size={26} />
        <span>
          Drop a YAML file here, or <span className="link">choose it</span>
        </span>
        <input
          type="file"
          accept=".yaml,.yml,text/yaml"
          className="sr-only"
          onChange={(e) => void take(e.target.files?.[0])}
        />
      </label>
      {problem && <ErrorNote error={new Error(problem)} />}
      <Field label="Text of the Datasheet">
        {(id) => (
          <textarea
            id={id}
            rows={8}
            spellCheck={false}
            className="field py-3 font-mono text-sm"
            value={value}
            onChange={(e) => onChange(e.target.value)}
          />
        )}
      </Field>
    </>
  );
}

export function Upload({ onClose }: { onClose: () => void }) {
  const [text, setText] = useState("");
  const [name, setName] = useState("");
  const navigate = useNavigate();
  const queries = useQueryClient();
  const upload = useMutation({
    mutationFn: () => data(api.POST("/datasheets", { body: { yaml: text, ...(name.trim() && { name }) } })),
    onSuccess: async (d) => {
      await queries.invalidateQueries();
      await navigate(`/datasheets/${d.id}`);
    },
  });
  return (
    <Modal wide title="Upload a Datasheet" onClose={onClose}>
      <p className="text-soft mb-4">It must be ACM2YAML 0.3. It is private until you publish it.</p>
      <FileText value={text} onChange={setText} />
      <Field label="Name" help="If it is empty, the one in the Datasheet.">
        {(id) => (
          <input
            id={id}
            className="field"
            maxLength={200}
            value={name}
            onChange={(e) => setName(e.target.value)}
          />
        )}
      </Field>
      <ErrorNote error={upload.error} />
      <button
        type="button"
        className="btn btn-go"
        disabled={!text.trim() || upload.isPending}
        onClick={() => upload.mutate()}
      >
        Upload the Datasheet
      </button>
    </Modal>
  );
}

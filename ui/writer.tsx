import React, { useEffect, useState } from "react";
import { api } from "./api";

export type Writer = { provider: string; model: string; endpoint: string };

export const writerReady = (w: Writer, copilot: boolean) =>
  w.provider === "copilot"
    ? copilot
    : !!w.model.trim() && (w.provider === "ollama" || !!w.endpoint.trim());

export function WriterPicker({
  value,
  change,
  copilot,
  material = true,
}: {
  value: Writer;
  change: (writer: Writer) => void;
  copilot: boolean;
  /** Whether uploaded files are sent, or only lesson text. */
  material?: boolean;
}) {
  const [models, list] = useState<string[] | null>(null),
    [problem, report] = useState("");
  const ollama = value.provider === "ollama";
  async function find() {
    report("");
    list(null);
    try {
      const found: string[] = (await api("models")).models;
      list(found);
      if (!found.includes(value.model))
        change({ ...value, provider: "ollama", model: found[0] || "" });
    } catch {
      report(
        "Ollama is not running. Install it from ollama.com, open it and download a model, then check again.",
      );
    }
  }
  useEffect(() => {
    if (ollama) find();
  }, [ollama]);
  return (
    <div className="writer">
      <label>
        Prepared by
        <select
          value={value.provider}
          onChange={(e) =>
            change({
              provider: e.target.value,
              model: "",
              endpoint:
                e.target.value === "server"
                  ? value.endpoint || "http://127.0.0.1:1234/v1"
                  : value.endpoint,
            })
          }
        >
          <option value="copilot">GitHub Copilot · online</option>
          <option value="ollama">
            Ollama · open-source model on this computer
          </option>
          <option value="server">
            Another local server · LM Studio, llama.cpp
          </option>
        </select>
      </label>
      {ollama && models && models.length > 0 && (
        <label>
          Downloaded model
          <select
            value={value.model}
            onChange={(e) => change({ ...value, model: e.target.value })}
          >
            {models.map((m) => (
              <option key={m}>{m}</option>
            ))}
          </select>
        </label>
      )}
      {value.provider === "server" && (
        <>
          <label>
            Server address
            <input
              maxLength={300}
              value={value.endpoint}
              onChange={(e) => change({ ...value, endpoint: e.target.value })}
            />
          </label>
          <label>
            Model name
            <input
              maxLength={200}
              value={value.model}
              onChange={(e) => change({ ...value, model: e.target.value })}
            />
          </label>
        </>
      )}
      {ollama && (problem || models?.length === 0) && (
        <p>
          {problem ||
            "Ollama has no downloaded model. Download one in Ollama, then check again."}{" "}
          <button onClick={find}>Check again</button>
        </p>
      )}
      <p>
        {value.provider !== "copilot"
          ? material
            ? "Your material stays on this computer. Local models read text only, and long files are shortened to excerpts. Results depend on the model, so check them closely."
            : "Your lessons stay on this computer. Results depend on the model, so check them closely."
          : copilot
            ? !material
              ? "The text of the chosen lessons is sent to GitHub Copilot and uses your Copilot allowance."
              : "The text and pictures from your files are sent to GitHub Copilot and use your Copilot allowance. Remove anything private first, such as student names or grades."
            : "GitHub Copilot is not installed. Install the Copilot CLI and run copilot login, or choose a model on this computer."}
      </p>
    </div>
  );
}

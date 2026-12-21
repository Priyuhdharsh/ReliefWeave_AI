// The backend does not stream per-agent progress. These helpers describe the outcome of
// the last run from the fields the API actually returns.

const STAGES = [
  { key: "supervisor", label: "Supervisor Agent", detail: "Plans the tasks" },
  { key: "research", label: "Research Agents", detail: "Retrieve evidence in parallel" },
  { key: "analysis", label: "Analysis Agent", detail: "Consolidates the findings" },
  { key: "validation", label: "Validation Agent", detail: "Checks the evidence support" },
];

export function deriveAgentSteps(result, running) {
  const hasMedia = Boolean(result?.media_evidence?.some((m) => m.media_type !== "weather"));
  const stages = hasMedia
    ? [{ key: "intake", label: "Multimodal Intake", detail: "Converts uploads to text" }, ...STAGES]
    : STAGES;

  if (running) {
    return stages.map((stage, index) => ({
      ...stage,
      state: index === 0 ? "running" : "pending",
      note: index === 0 ? "Running" : "Pending",
    }));
  }
  if (!result) return stages.map((stage) => ({ ...stage, state: "pending", note: "Idle" }));

  const research = result.research_results || [];
  const blocked = result.blocked_results || [];
  const total = research.length + blocked.length;
  const problems = blocked.length + research.filter((r) => r.status !== "completed").length;
  const validation = result.validation_status;

  return stages.map((stage) => {
    switch (stage.key) {
      case "intake": {
        const bad = result.media_evidence.filter((m) => m.media_type !== "weather" && m.status !== "used").length;
        return { ...stage, state: bad ? "warn" : "done", note: bad ? `${bad} file(s) not processed` : "Done" };
      }
      case "supervisor":
        return { ...stage, state: total ? "done" : "warn", note: total ? `${total} task(s) planned` : "No tasks" };
      case "research":
        return {
          ...stage,
          state: problems ? "warn" : "done",
          note: problems ? `${problems} of ${total} failed or blocked` : "Done",
        };
      case "analysis":
        return { ...stage, state: result.analysis ? "done" : "warn", note: result.analysis ? "Done" : "No analysis" };
      default:
        return {
          ...stage,
          state: validation === "supported" ? "done" : "warn",
          note: validation ? String(validation).replaceAll("_", " ") : "Not returned",
        };
    }
  });
}

// Source file names shown under an answer. Local paths are reduced to the file name.
export function extractSources(result) {
  const found = new Set();
  for (const item of result?.research_results || []) {
    for (const match of String(item.evidence_context || "").matchAll(/^Source:\s*(.+)$/gm)) {
      const name = match[1].trim().split(/[\\/]/).pop();
      if (name && !name.startsWith("Uploaded ")) found.add(name);
    }
  }
  for (const media of result?.media_evidence || []) {
    if (media.status === "used") found.add(media.name);
  }
  return [...found];
}

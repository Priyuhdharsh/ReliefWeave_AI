// Finds which map records the agents talked about. The API returns text, not coordinates, so a
// record is "mentioned" when its name or location appears in the agent's answer as a whole phrase.

const TOO_GENERIC = new Set(["chennai", "tamil nadu", "india", "city", "area", "unknown"]);
const escape = (text) => text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
const norm = (text) => String(text || "").toLowerCase().replace(/\s+/g, " ").trim();

// The answer the agents produced: the analysis plus each research task's result.
export function agentAnswerText(result) {
  if (!result) return "";
  const parts = [result.analysis || result.final_response || ""];
  for (const item of result.research_results || []) parts.push(item.result || "");
  return parts.join("\n");
}

export function mentionedIds(points, text) {
  const haystack = ` ${norm(text).replace(/[^a-z0-9]+/g, " ")} `;
  const ids = new Set();
  if (!haystack.trim()) return ids;
  for (const point of points) {
    for (const term of point.terms || []) {
      const clean = norm(term).replace(/[^a-z0-9]+/g, " ").trim();
      if (clean.length < 4 || TOO_GENERIC.has(clean)) continue;
      if (haystack.includes(` ${clean} `)) {
        ids.add(point.id);
        break;
      }
    }
  }
  return ids;
}

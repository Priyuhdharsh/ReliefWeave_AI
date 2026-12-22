import { useCallback, useRef, useState } from "react";
import { api } from "../api/client.js";

export const MAX_FILES = 5;

const CLARIFY_PREFIX = "Goal clarification is required before planning:";
const MAX_GOAL_CHARS = 12000;

// Chat state for the Ask ReliefWeave panel. Attached files are uploaded first, then
// their ids are sent with the goal so every agent can use the extracted evidence.
export function useAssistant() {
  const [messages, setMessages] = useState([]);
  const [running, setRunning] = useState(false);
  const [lastResult, setLastResult] = useState(null);
  const [draft, setDraft] = useState("");
  // When the planner asks a clarifying question, the next message is the answer to it. It is sent
  // together with the original goal, otherwise the answer is analysed alone and the question repeats.
  const pending = useRef(null);

  const send = useCallback(async (goal, files = []) => {
    const text = goal.trim();
    if (text.length < 10) {
      setMessages((m) => [...m, { role: "assistant", error: true, text: "Please describe the objective in a little more detail (at least 10 characters)." }]);
      return false;
    }
    if (files.length > MAX_FILES) {
      setMessages((m) => [...m, { role: "assistant", error: true, text: `Attach at most ${MAX_FILES} files per request.` }]);
      return false;
    }

    setMessages((m) => [...m, { role: "user", text, files: files.map((f) => f.name) }]);
    setRunning(true);
    try {
      const ids = [];
      for (const file of files) ids.push((await api.uploadAttachment(file)).attachment_id);
      const clarifying = pending.current;
      const goalToSend = clarifying
        ? `${clarifying.goal}\n\nClarifying question: ${clarifying.question}\nUser's answer: ${text}`.slice(0, MAX_GOAL_CHARS)
        : text;
      const result = await api.coordinate(goalToSend, ids);
      pending.current = null;
      setLastResult(result);
      setMessages((m) => [...m, { role: "assistant", result }]);
      return true;
    } catch (error) {
      const message = error.message || "The request failed.";
      if (message.startsWith(CLARIFY_PREFIX)) {
        pending.current = {
          goal: pending.current ? pending.current.goal : text,
          question: message.slice(CLARIFY_PREFIX.length).trim(),
        };
      }
      setMessages((m) => [...m, { role: "assistant", error: true, text: message }]);
      return false;
    } finally {
      setRunning(false);
    }
  }, []);

  return { messages, running, lastResult, draft, setDraft, send };
}

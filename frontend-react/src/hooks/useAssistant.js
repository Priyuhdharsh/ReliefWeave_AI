import { useCallback, useState } from "react";
import { api } from "../api/client.js";

export const MAX_FILES = 5;

// Chat state for the Ask ReliefWeave panel. Attached files are uploaded first, then
// their ids are sent with the goal so every agent can use the extracted evidence.
export function useAssistant() {
  const [messages, setMessages] = useState([]);
  const [running, setRunning] = useState(false);
  const [lastResult, setLastResult] = useState(null);
  const [draft, setDraft] = useState("");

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
      const result = await api.coordinate(text, ids);
      setLastResult(result);
      setMessages((m) => [...m, { role: "assistant", result }]);
      return true;
    } catch (error) {
      setMessages((m) => [...m, { role: "assistant", error: true, text: error.message || "The request failed." }]);
      return false;
    } finally {
      setRunning(false);
    }
  }, []);

  return { messages, running, lastResult, draft, setDraft, send };
}

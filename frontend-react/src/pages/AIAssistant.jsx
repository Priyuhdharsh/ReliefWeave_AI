import { useOutletContext } from "react-router-dom";
import AskPanel from "../components/AskPanel.jsx";
import AgentExecution from "../components/AgentExecution.jsx";
import { useAuth } from "../auth/AuthContext.jsx";

export default function AIAssistant() {
  const { user } = useAuth();
  const { assistant } = useOutletContext();
  return (
    <section className="page">
      <h2 className="page-title">AI Assistant</h2>
      <p className="foot">Describe a goal, optionally attach photos, videos or documents. The agents plan, research, analyse and validate, then you approve or reject the recommendation.</p>
      <div className="two-col">
        <AskPanel assistant={assistant} canUse={user.role === "Coordinator"} />
        <AgentExecution result={assistant.lastResult} running={assistant.running} />
      </div>
    </section>
  );
}

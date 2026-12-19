import { NavLink } from "react-router-dom";
import {
  Activity, BarChart3, Boxes, FileText, Hospital, Home, LayoutDashboard, Plug, ScrollText,
  Network, ScanSearch, Settings, Siren, Sparkles, Workflow,
} from "lucide-react";

const ICONS = {
  Dashboard: LayoutDashboard, Incidents: Siren, Resources: Boxes, Hospitals: Hospital, Shelters: Home,
  "AI Assistant": Sparkles, "Agent Monitor": Activity, "RAG Pipeline": Workflow, Evaluations: BarChart3,
  Reports: FileText, "MCP Tools": Plug, Settings, "Audit Logs": ScrollText,
  "Knowledge Graph": Network, "Evidence Search": ScanSearch,
};

const PATHS = {
  Dashboard: "/", Incidents: "/incidents", Resources: "/resources", Hospitals: "/hospitals",
  Shelters: "/shelters", Evaluations: "/evaluations",
  "Knowledge Graph": "/knowledge-graph", "Evidence Search": "/evidence-search",
  "AI Assistant": "/ai-assistant", "Agent Monitor": "/agent-monitor", "RAG Pipeline": "/rag-pipeline",
  "MCP Tools": "/mcp-tools", Reports: "/reports", Settings: "/settings", "Audit Logs": "/audit-logs",
};

export const NAVIGATION = {
  Coordinator: {
    main: ["Dashboard", "Incidents", "Resources", "Hospitals", "Shelters", "AI Assistant", "Agent Monitor", "RAG Pipeline", "Knowledge Graph", "Evidence Search", "Evaluations", "Reports"],
    system: ["MCP Tools", "Settings", "Audit Logs"],
  },
  Hospital: { main: ["Dashboard", "Incidents", "Resources", "Hospitals", "Shelters", "Evidence Search", "Reports"], system: ["Settings"] },
  Stakeholder: { main: ["Dashboard", "Incidents", "Resources", "Hospitals", "Shelters", "Knowledge Graph", "Evidence Search", "Reports"], system: ["Settings"] },
};

export const pathFor = (name) => PATHS[name] || `/soon/${encodeURIComponent(name)}`;

function Item({ name }) {
  const Icon = ICONS[name] || LayoutDashboard;
  return (
    <NavLink to={pathFor(name)} end className={({ isActive }) => `nav-item${isActive ? " active" : ""}`}>
      <Icon size={17} aria-hidden="true" /> {name}
    </NavLink>
  );
}

export default function Sidebar({ role }) {
  const nav = NAVIGATION[role] || NAVIGATION.Stakeholder;
  return (
    <aside className="sidebar">
      <div className="brand">
        <div className="brand-mark" aria-hidden="true">RW</div>
        <div>
          <div className="brand-name">ReliefWeave AI</div>
          <div className="brand-sub">AI-Powered Disaster Response</div>
        </div>
      </div>
      <nav aria-label="Main">{nav.main.map((name) => <Item key={name} name={name} />)}</nav>
      <div className="nav-heading">System</div>
      <nav aria-label="System">{nav.system.map((name) => <Item key={name} name={name} />)}</nav>
    </aside>
  );
}

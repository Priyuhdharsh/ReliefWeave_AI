import { useEffect, useState } from "react";
import { LogOut, TriangleAlert, UserRound } from "lucide-react";

function useClock() {
  const [now, setNow] = useState(() => new Date());
  useEffect(() => {
    const timer = setInterval(() => setNow(new Date()), 30000);
    return () => clearInterval(timer);
  }, []);
  return now;
}

export default function Topbar({ user, activeIncidents, onSignOut }) {
  const now = useClock();
  const date = now.toLocaleDateString("en-GB", { day: "2-digit", month: "short", year: "numeric" });
  const time = now.toLocaleTimeString("en-US", { hour: "2-digit", minute: "2-digit" });

  return (
    <header className="topbar">
      <div>
        <h1>Emergency Response Command Center</h1>
        <p className="tagline">Detect · Reason · Retrieve · Recommend · Coordinate</p>
      </div>
      <div className="topbar-right">
        {activeIncidents > 0 && (
          <div className="disaster-pill" role="status">
            <TriangleAlert size={15} aria-hidden="true" /> Active incidents: {activeIncidents} · Chennai
          </div>
        )}
        <div className="clock">{date}, {time}</div>
        <div className="user-chip">
          <UserRound size={16} aria-hidden="true" />
          <div>
            <div className="user-name">{user.username}</div>
            <div className="user-role">{user.role}</div>
          </div>
        </div>
        <button className="icon-btn" onClick={onSignOut} aria-label="Sign out" title="Sign out">
          <LogOut size={16} />
        </button>
      </div>
    </header>
  );
}

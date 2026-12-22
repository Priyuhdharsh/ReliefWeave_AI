export default function KpiCard({ icon: Icon, label, value, note, tone = "purple" }) {
  return (
    <div className={`kpi kpi-${tone}`}>
      <span className="kpi-icon" aria-hidden="true">
        <Icon size={20} />
      </span>
      <div>
        <div className="kpi-label">{label}</div>
        <div className="kpi-value">{value}</div>
        {note && <div className="kpi-note">{note}</div>}
      </div>
    </div>
  );
}

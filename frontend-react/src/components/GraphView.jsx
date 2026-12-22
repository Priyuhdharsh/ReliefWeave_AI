// A small dependency-free SVG drawing of a graph. Seed nodes sit in the centre,
// the others on an outer ring. The node list below it is the accessible version.

export const TYPE_COLORS = {
  incident: "#ff4d5e", hospital: "#35c7e8", shelter: "#3ddc97", resource: "#ffa24c",
  location: "#8b9bc0", category: "#7c5cff", evidence: "#f5d442", document: "#4d8dff",
};

const SIZE = 420;
const CENTER = SIZE / 2;

export function layout(nodes) {
  const seeds = nodes.filter((n) => n.is_seed);
  const rest = nodes.filter((n) => !n.is_seed);
  const place = (list, radius, offset = 0) =>
    list.map((node, i) => {
      const angle = offset + (2 * Math.PI * i) / Math.max(list.length, 1) - Math.PI / 2;
      return [node.id, { x: CENTER + radius * Math.cos(angle), y: CENTER + radius * Math.sin(angle) }];
    });
  // With no seeds (the overview), everything goes on one ring.
  const positions = seeds.length
    ? [...place(seeds, seeds.length === 1 ? 0 : 55), ...place(rest, 165, Math.PI / 7)]
    : place(rest, 165);
  return Object.fromEntries(positions);
}

export default function GraphView({ nodes, edges, selected, onSelect }) {
  if (!nodes.length) return <p className="foot">Nothing to draw.</p>;
  const pos = layout(nodes);
  const drawn = edges.filter((e) => pos[e.source] && pos[e.target]);
  return (
    <div className="graph-wrap">
      <svg viewBox={`0 0 ${SIZE} ${SIZE}`} role="img" aria-label={`Graph with ${nodes.length} nodes and ${drawn.length} relationships`}>
        {drawn.map((e, i) => (
          <line key={i} x1={pos[e.source].x} y1={pos[e.source].y} x2={pos[e.target].x} y2={pos[e.target].y}
            className={e.relation === "NEAR" ? "edge near" : "edge"}>
            <title>{e.relation}</title>
          </line>
        ))}
        {nodes.map((n) => (
          <g key={n.id} transform={`translate(${pos[n.id].x} ${pos[n.id].y})`} className="gnode"
            onClick={() => onSelect?.(n.id)} role="presentation">
            <circle r={n.is_seed ? 11 : 8} fill={TYPE_COLORS[n.type] || "#8b9bc0"}
              className={selected === n.id ? "selected" : ""} />
            <title>{n.label}</title>
            <text y={-13} textAnchor="middle">{n.label.length > 18 ? `${n.label.slice(0, 17)}…` : n.label}</text>
          </g>
        ))}
      </svg>
      <ul className="legend" aria-label="Legend">
        {Object.entries(TYPE_COLORS).map(([type, color]) => (
          <li key={type}><span className="dot" style={{ background: color }} />{type}</li>
        ))}
      </ul>
    </div>
  );
}

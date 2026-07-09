import { TECHSTAX_LOGO } from "./logo";
import type { Network } from "./types";

export function TopBar() {
  return (
    <div className="topbar">
      <div className="brand">
        <div className="logomark">₹</div>
        MSME Lead &amp; Health Score <span>· Relationship Manager Console</span>
      </div>
      <div className="user">officer.demo<div className="avatar">OD</div></div>
    </div>
  );
}

export function Footer({ light = false }: { light?: boolean }) {
  return (
    <div className="footer" style={light ? { color: "#CFE3DB" } : undefined}>
      Created by <img src={TECHSTAX_LOGO} alt="TechStaX" style={light ? { opacity: 1 } : undefined} />
    </div>
  );
}

export function initials(name: string) {
  const parts = name.replace(/\./g, "").split(" ").filter(Boolean);
  return (parts.length >= 2 ? parts[0][0] + parts[1][0] : name.slice(0, 2)).toUpperCase();
}

// Radial network graph as inline SVG
export function NetworkGraph({ net }: { net: Network }) {
  const W = 620, H = 300, cx = W / 2, cy = H / 2;
  const self = net.nodes.find((n) => n.type === "self");
  const others = net.nodes.filter((n) => n.type !== "self");
  const pos: Record<string, [number, number]> = {};
  if (self) pos[self.id] = [cx, cy];
  others.forEach((n, i) => {
    const ang = -Math.PI / 2 + (i * 2 * Math.PI) / Math.max(others.length, 1);
    const r = n.type === "shell" ? 115 : 100;
    pos[n.id] = [cx + r * Math.cos(ang), cy + r * Math.sin(ang)];
  });
  return (
    <svg viewBox={`0 0 ${W} ${H}`} width="100%" height={H} style={{ background: "#FAFCFB", borderRadius: 10 }}>
      <defs>
        <marker id="ar" markerWidth="8" markerHeight="8" refX="7" refY="3" orient="auto"><path d="M0,0 L7,3 L0,6" fill="#B8CFC7" /></marker>
        <marker id="arR" markerWidth="8" markerHeight="8" refX="7" refY="3" orient="auto"><path d="M0,0 L7,3 L0,6" fill="#A32D2D" /></marker>
      </defs>
      {net.edges.map((e, i) => {
        const s = pos[e.src], d = pos[e.dst];
        if (!s || !d) return null;
        return e.fraud ? (
          <line key={i} x1={s[0]} y1={s[1]} x2={d[0]} y2={d[1]} stroke="#A32D2D" strokeWidth={2.5} strokeDasharray="5,3" markerEnd="url(#arR)" />
        ) : (
          <line key={i} x1={s[0]} y1={s[1]} x2={d[0]} y2={d[1]} stroke="#B8CFC7" strokeWidth={1.5} markerEnd="url(#ar)" />
        );
      })}
      {net.nodes.map((n, i) => {
        const [x, y] = pos[n.id] || [0, 0];
        if (n.type === "self")
          return (<g key={i}><circle cx={x} cy={y} r={30} fill="#0B3B36" /><text x={x} y={y} fontSize={9} fill="#fff" textAnchor="middle" dy={3} fontWeight={700}>BUSINESS</text></g>);
        if (n.type === "shell")
          return (<g key={i}><circle cx={x} cy={y} r={22} fill="#FCEBEB" stroke="#A32D2D" strokeWidth={2} /><text x={x} y={y} fontSize={8} fill="#A32D2D" textAnchor="middle" dy={3}>{n.id.slice(0, 8)}</text></g>);
        return (<g key={i}><circle cx={x} cy={y} r={20} fill="#E6F2ED" stroke="#0F6E56" /><text x={x} y={y} fontSize={7.5} fill="#1F2A28" textAnchor="middle" dy={3}>{n.id.slice(0, 9)}</text></g>);
      })}
      {net.has_fraud_loop && <text x={10} y={20} fontSize={12} fill="#A32D2D" fontWeight={700}>⚠ Circular fund loop detected</text>}
    </svg>
  );
}

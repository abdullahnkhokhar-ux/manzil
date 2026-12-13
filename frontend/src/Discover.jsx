import { useState } from "react";
import { motion } from "framer-motion";
import { Users, Baby, CalendarDays, Plane, TrainFront, Car, Home, Globe2, Building2, Compass, TriangleAlert, ShieldCheck } from "lucide-react";
import { API } from "./config.js"; import { useDests, useGeo } from "./hooks.js"; import Stage from "./Stage.jsx";
import { Stepper, Seg, LocateCard, Money } from "./Pickers.jsx";
const pkr = n => "PKR " + Math.round(n).toLocaleString(), COL = { transport: "#4CC9F0", hotel: "#FFB84D", activities: "#FF6B81" };
export default function Discover() {
  const { dests, err: derr } = useDests(), geo = useGeo(dests), me = geo.me;
  const [f, setF] = useState({ budget: 20000, adults: 2, children: 0, days: 3, scope: "country", mode: "car" });
  const [res, setRes] = useState(null), [sel, setSel] = useState(null), [busy, setBusy] = useState(false), [err, setErr] = useState("");
  const set = (k, v) => setF(s => ({ ...s, [k]: v, ...(k === "scope" && v === "abroad" ? { mode: "plane" } : {}) }));
  const people = f.adults + f.children, total = people * f.budget;
  const run = async () => {
    if (!me) return setErr("Allow location or choose your city first."); setBusy(true); setErr(""); setSel(null);
    try { const r = await fetch(API + "/plan", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ origin: me, people, children: f.children, budget_pp: f.budget, scope: f.scope, transport: f.mode, days: f.days }) });
      if (!r.ok) setErr(`The backend answered with an error (${r.status}). Look at the backend terminal for the message.`); else { const j = await r.json(); setRes(j); setSel(j.best || null); } }
    catch { setErr("Could not reach the backend. Start it with python run_backend.py in the manzil folder."); } setBusy(false);
  };
  const cards = res ? [res.best, ...(res.alternatives || [])].filter(Boolean) : [];
  return <div className="app"><main><Stage me={me} dest={sel?.destination} mode={f.mode} />
    <aside className="panel glass"><div className="stack"><h2>Discover where your budget goes</h2>
      {derr && <div className="warn"><TriangleAlert size={16} />{derr}</div>}
      <LocateCard geo={geo} dests={dests} />
      <Seg value={f.scope} set={v => set("scope", v)} opts={[["city", "In my city", Building2], ["country", "In my country", Home], ["abroad", "Abroad", Globe2]]} />
      <label className="field col"><span className="lbl">Budget per person</span><b className="big">{pkr(f.budget)}</b>
        <input type="range" min="1000" max={f.scope === "abroad" ? 500000 : 150000} step="1000" value={f.budget} onChange={e => set("budget", +e.target.value)} /></label>
      <small className="note">{people} {people === 1 ? "traveller" : "travellers"}, total budget <b>{pkr(total)}</b></small>
      <Stepper label="Adults" I={Users} value={f.adults} set={v => set("adults", v)} min={1} /><Stepper label="Children" I={Baby} value={f.children} set={v => set("children", v)} />
      <Stepper label="Days" I={CalendarDays} value={f.days} set={v => set("days", v)} min={1} max={30} />
      <Seg value={f.mode} set={v => set("mode", v)} opts={[["car", "Road", Car], ["train", "Train", TrainFront], ["plane", "Flight", Plane]]} />
      <button className="cta wide" disabled={busy} onClick={run}><Compass size={16} />Find destinations</button>
      {busy && <div className="skeleton" />}{err && <div className="warn"><TriangleAlert size={16} />{err}</div>}
      {res && !cards.length && <div className="warn stack"><span><TriangleAlert size={16} /> {res.notes?.[0]}</span>
        {res.hint?.length > 0 && <><span>These would fit your budget. Pick one, then press Find destinations:</span>
          <div className="chips">{res.hint.map(k => <button key={k} onClick={() => set("scope", k)}>{{ city: "In my city", country: "In my country", abroad: "Abroad" }[k]}</button>)}</div></>}</div>}
      {cards.map((c, i) => { const d = c.destination, on = sel?.destination.name === d.name, pct = Math.min(100, c.breakdown.total / total * 100);
        return <motion.div key={d.name + d.country} className={"dcard" + (on ? " on" : "")} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * .06 }}>
          <button onClick={() => setSel(c)} className="dhead"><span><b>{d.name}</b><small>{d.country}</small></span><b className="price">{pkr(c.breakdown.total)}</b></button>
          <div className="meter"><i style={{ width: pct + "%" }} /></div><small className="note">Uses {Math.round(pct)}% of your budget</small>
          {c.places?.length > 0 && <div className="chips">{c.places.slice(0, 4).map(p => <span key={p.name}>{p.name}</span>)}</div>}
          {on && <div className="stack">{["transport", "hotel", "activities"].map(k => <div key={k} className="row"><span style={{ color: COL[k] }}>{k}</span><b>{pkr(c.breakdown[k])}</b></div>)}
            {c.visa && <div className="row"><span><ShieldCheck size={14} />Visa</span><b>{c.visa}</b></div>}
            {c.packages?.map((p, j) => <div key={j} className="row"><span>{p.package_name}</span><b>{pkr(p.price_pkr)}</b></div>)}</div>}
        </motion.div>; })}
      {cards.length > 0 && res?.notes?.slice(-1).map((n, i) => <small key={i} className="note">{n}</small>)}
    </div></aside></main></div>;
}

import { useEffect, useRef, useState } from "react";
import { animate } from "framer-motion";
import { API } from "./config.js";
import { MapPin, LocateFixed, Minus, Plus, X, Search } from "lucide-react";
export const Stepper = ({ label, I, value, set, min = 0, max = 30 }) => <div className="field"><span className="lbl"><I size={15} />{label}</span>
  <span className="step"><button aria-label={"Fewer " + label} onClick={() => set(Math.max(min, value - 1))}><Minus size={14} /></button><b>{value}</b>
  <button aria-label={"More " + label} onClick={() => set(Math.min(max, value + 1))}><Plus size={14} /></button></span></div>;
export const Seg = ({ value, set, opts }) => <div className="seg">{opts.map(([k, l, I]) => <button key={k} className={value === k ? "on" : ""} onClick={() => set(k)}>{I && <I size={14} />}{l}</button>)}</div>;
export function Money({ v }) {
  const r = useRef(null);
  useEffect(() => { const c = animate(0, v, { duration: 1, ease: "easeOut", onUpdate: x => r.current && (r.current.textContent = "PKR " + Math.round(x).toLocaleString()) }); return () => c.stop(); }, [v]);
  return <span ref={r}>PKR 0</span>;
}
export function LocateCard({ geo, dests }) {
  const [edit, setEdit] = useState(false);
  const cities = dests.filter(x => x.kind !== "area"), pick = v => { const d = cities.find(x => `${x.name}, ${x.country}` === v); if (d) { geo.setMe(d); setEdit(false); } };
  return <div className="stack">
    {geo.me && !edit && <div className="from"><MapPin size={16} color="#2EE6A8" /><span>You are in {geo.me.name}, {geo.me.country}</span><button className="link" onClick={() => setEdit(true)}>Change</button></div>}
    {geo.me && !edit && geo.fix && (geo.fix.km > 25 || geo.fix.accuracyKm > 15) && <div className="warn"><LocateFixed size={16} />{geo.fix.accuracyKm > 15 ? `Your device gave only an approximate position (about ${Math.round(geo.fix.accuracyKm)} km). ` : ""}{geo.fix.km > 25 ? `The nearest city is ${geo.me.name}, ${Math.round(geo.fix.km)} km away. ` : ""}Press Change if this is not your city.</div>}
    {geo.status === "asking" && <div className="from"><LocateFixed size={16} />Finding your location. Please allow access.</div>}
    {geo.status === "denied" && !edit && <div className="warn">Location is blocked. Choose your city or allow location in your browser.</div>}
    {(edit || geo.status === "denied") && <><label className="field"><Search size={15} /><input list="locs" placeholder="Type your city" onChange={e => pick(e.target.value)} /></label>
      <datalist id="locs">{cities.map((d, i) => <option key={i} value={`${d.name}, ${d.country}`} />)}</datalist>
      <button className="ghost" onClick={() => { setEdit(false); geo.ask(); }}><LocateFixed size={16} />Use GPS</button></>}
  </div>;
}
const ALIAS = { usa: "united states", us: "united states", america: "united states", uk: "united kingdom", uae: "united arab emirates" }, POP = ["Skardu", "Karimabad (Hunza)", "Murree", "Islamabad", "Naran", "Lahore", "Karachi", "Dubai", "Istanbul", "London", "Paris", "Tokyo"];
export function DestPicker({ dests, me, value, onPick }) {
  const [q, setQ] = useState(""), t = q.trim().toLowerCase(), a = ALIAS[t] || t;
  const pool = dests.filter(d => d.name !== me?.name);
  const exact = pool.filter(d => d.country.toLowerCase() === a);
  let title = "Popular", list = POP.map(n => pool.find(d => d.name === n)).filter(Boolean);
  if (t) { if (exact.length) { title = "Cities in " + exact[0].country; list = exact; }
    else { title = "Matches"; list = [...pool.filter(d => d.name.toLowerCase().includes(a)), ...pool.filter(d => d.country.toLowerCase().includes(a))]; } }
  const [rem, setRem] = useState([]);
  useEffect(() => { setRem([]); if (t.length < 3 || list.length) return; const h = setTimeout(() => fetch(`${API}/search?q=${encodeURIComponent(t)}`).then(r => r.json()).then(setRem).catch(() => {}), 250); return () => clearTimeout(h); }, [t, list.length]);
  return <div className="stack">
    {value ? <div className="from"><MapPin size={16} color="#FFB84D" /><span>Going to {value.name}, {value.country}</span><button className="link" aria-label="Clear destination" onClick={() => { onPick(null); setQ(""); }}><X size={14} /></button></div> :
      <label className="field quick"><Search size={15} /><input value={q} onChange={e => setQ(e.target.value)} placeholder="Type a city or a country, for example Skardu or USA" /></label>}
    {!value && <><small className="note">{title}</small><div className="chips">{(list.length ? list : rem).slice(0, 36).map((d, i) => <button key={i} onClick={() => onPick(d)}>{d.name}<small>{d.country}</small></button>)}
      {!list.length && !rem.length && <small className="note">No match. Try another spelling.</small>}</div></>}
  </div>;
}

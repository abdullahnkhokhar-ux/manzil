import { useEffect, useState } from "react";
import { motion } from "framer-motion";
import { Users, Baby, CalendarDays, Wallet, Sun, Briefcase, Crown, BedDouble, Star, Plane, TrainFront, Car, Phone, Hotel, ShieldCheck, TriangleAlert, Sparkles, Copy, CalendarRange, ShieldAlert, Bookmark, Trash2, MessageSquare, Route } from "lucide-react";
import { API } from "./config.js"; import { useDests, useGeo } from "./hooks.js"; import Stage from "./Stage.jsx";
import { Stepper, Seg, LocateCard, DestPicker, Money } from "./Pickers.jsx";
const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
const HOTELS = [["budget", "Budget", Wallet, "Simple and affordable"], ["resort", "Resort", Sun, "Relaxed, with facilities"], ["business", "Business", Briefcase, "Central and practical"], ["luxury", "Luxury", Crown, "Top comfort and service"]];
const MODES = [["car", "Car", Car], ["train", "Train", TrainFront], ["plane", "Plane", Plane]], COL = { transport: "#4CC9F0", hotel: "#FFB84D", activities: "#FF6B81" };
const pkr = n => "PKR " + Math.round(n).toLocaleString();
export default function PlanTrip() {
  const { dests, err: derr } = useDests(), geo = useGeo(dests), me = geo.me;
  const [dest, setDest] = useState(null), [res, setRes] = useState(null), [busy, setBusy] = useState(false), [err, setErr] = useState("");
  const [f, setF] = useState({ adults: 2, children: 0, days: 3, hotel: "business", room: "standard", mode: "car", month: MONTHS[new Date().getMonth()], lead: 30, rooms: null });
  const set = (k, v) => setF(s => ({ ...s, [k]: v }));
  const autoRooms = Math.max(Math.ceil(f.adults / 2), Math.ceil((f.adults + f.children) / 4), 1); // used until you pick a number
  const [sim, setSim] = useState([]), [quick, setQuick] = useState(""), [saved, setSaved] = useState(() => { try { return JSON.parse(localStorage.getItem("manzil_trips")) || []; } catch { return []; } });
  useEffect(() => { if (!dest) return setSim([]); fetch(`${API}/similar?name=${encodeURIComponent(dest.name)}&country=${encodeURIComponent(dest.country)}`).then(r => r.json()).then(setSim).catch(() => setSim([])); }, [dest]);
  const keep = n => { setSaved(n); try { localStorage.setItem("manzil_trips", JSON.stringify(n)); } catch {} };
  const applyQuick = async () => {
    const q = parseQuick(quick, dests); let d = q.dest;
    if (!d) { const w = quick.split(/\d/)[0].trim(); if (w.length >= 3) { try { d = (await (await fetch(`${API}/search?q=${encodeURIComponent(w)}`)).json())[0]; } catch {} } }
    if (d) { setDest(d); setRes(null); } setF(s => ({ ...s, ...q.f }));
  };
  const run = async () => {
    if (!me || !dest) return setErr("Choose where you are going first."); setBusy(true); setErr("");
    try {
      const all = await Promise.all(MODES.map(async ([m]) => [m, await (await fetch(API + "/estimate", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ origin: me, dest, adults: f.adults, children: f.children, days: f.days, transport: m, hotel: f.hotel, room: f.room, month: f.month, lead: f.lead, rooms: f.rooms || autoRooms }) })).json()]));
      const o = Object.fromEntries(all); setRes(o); if (o[f.mode]?.error) { const ok = MODES.find(([m]) => !o[m].error); if (ok) set("mode", ok[0]); }
    } catch { setErr("Could not reach the backend, or it returned an error. Check that python run_backend.py is running and look at its terminal."); } setBusy(false);
  };
  const r = res && !res[f.mode]?.error ? res[f.mode] : null;
  const per = r ? Math.ceil(Math.min(r.places.length, f.days * 3) / f.days) || 1 : 1;
  const plan = r ? Array.from({ length: f.days }, (_, i) => r.places.slice(i * per, (i + 1) * per)).filter(x => x.length) : [];
  const copy = () => navigator.clipboard?.writeText(`Manzil trip: ${me.name} to ${dest.name}, ${f.days} days, ${f.adults} adults, ${f.children} children, ${f.mode}. Estimate ${pkr(r.bracket[0])} to ${pkr(r.bracket[1])}.`);
  return <div className="app"><main><Stage me={me} dest={dest} mode={f.mode} />
    <aside className="panel glass"><div className="stack"><h2>Plan a trip</h2>
      {derr && <div className="warn"><TriangleAlert size={16} />{derr}</div>}
      <label className="field quick"><span className="lbl"><MessageSquare size={15} /></span><input value={quick} onChange={e => setQuick(e.target.value)} onKeyDown={e => e.key === "Enter" && applyQuick()} placeholder="Quick plan, e.g. Skardu 5 din 2 log luxury" /></label>
      <LocateCard geo={geo} dests={dests} />
      <h2>Where to?</h2><DestPicker dests={dests} me={me} value={dest} onPick={d => { setDest(d); setRes(null); }} />
      <h2>Who is coming</h2><Stepper label="Adults" I={Users} value={f.adults} set={v => set("adults", v)} min={1} /><Stepper label="Children" I={Baby} value={f.children} set={v => set("children", v)} /><Stepper label="Rooms" I={BedDouble} value={f.rooms || autoRooms} set={v => set("rooms", v)} min={1} max={20} />
      <h2>How long and when</h2><Stepper label="Days" I={CalendarDays} value={f.days} set={v => set("days", v)} min={1} max={30} />
      <div className="seg">{[1, 2, 3, 7].map(n => <button key={n} className={f.days === n ? "on" : ""} onClick={() => set("days", n)}>{n} {n === 1 ? "day" : "days"}</button>)}</div>
      <label className="field"><span className="lbl"><CalendarRange size={15} />Month</span><select value={f.month} onChange={e => set("month", e.target.value)}>{MONTHS.map(m => <option key={m}>{m}</option>)}</select></label>
      <label className="field"><span className="lbl"><CalendarDays size={15} />Booking made</span><select value={f.lead} onChange={e => set("lead", +e.target.value)}>{[3, 7, 14, 30, 60, 90, 180].map(n => <option key={n} value={n}>{n} days ahead</option>)}</select></label>
      <h2>Hotel type</h2><div className="opts">{HOTELS.map(([k, l, I, d]) => <button key={k} className={"opt" + (f.hotel === k ? " on" : "")} onClick={() => set("hotel", k)}><I size={18} /><b>{l}</b><small>{d}</small></button>)}</div>
      <h2>Room type</h2><Seg value={f.room} set={v => set("room", v)} opts={[["standard", "Standard", BedDouble], ["deluxe", "Deluxe", Star], ["suite", "Suite", Crown]]} />
      <button className="cta wide" disabled={busy} onClick={run}><Sparkles size={16} />Get price and contacts</button>
      {busy && <div className="skeleton" />}{err && <div className="warn"><TriangleAlert size={16} />{err}</div>}
      {res && <><h2>Travel by</h2><div className="modes">{MODES.map(([k, l, I]) => { const x = res[k]; return <button key={k} disabled={!!x.error} className={"mode col" + (f.mode === k ? " on" : "")} style={{ "--c": { plane: "#4CC9F0", train: "#FFB84D", car: "#FF6B81" }[k] }} onClick={() => set("mode", k)}><I size={18} />{l}<small>{x.error ? "n/a" : pkr(x.breakdown.total)}</small>{!x.error && <small>{x.km.toLocaleString()} km</small>}</button>; })}</div></>}
      {r && <motion.div className="result" initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }}>
        <h2>{dest.name}, {dest.country}</h2><div className="total"><Money v={r.bracket[0]} /> to <Money v={r.bracket[1]} /></div>
        <small className="note">About {pkr(r.breakdown.total / (f.adults + f.children))} per person. Range covers how far each part could be off.</small>
        <div className="row"><span><Route size={14} />Distance by {f.mode}</span><b>{r.km.toLocaleString()} km{r.hours ? `, about ${r.hours < 10 ? r.hours.toFixed(1) : Math.round(r.hours)} h` : ""}</b></div><small className="note">Distance source: {r.km_source}{r.stops ? `, via ${r.stops.join(", ")}` : ""}.</small>
        {f.mode !== "car" && r.road_km != null && <div className="row"><span><Car size={14} />By road</span><b>{r.road_km.toLocaleString()} km, about {r.road_hours < 10 ? r.road_hours.toFixed(1) : Math.round(r.road_hours)} h</b></div>}
        <div className="row"><span><BedDouble size={14} />Room per night ({r.rooms} {r.rooms === 1 ? "room" : "rooms"})</span><b>{pkr(r.night_price)}</b></div><small className="note">{r.price_note}.</small>
        <div className="bar">{["transport", "hotel", "activities"].map(k => <motion.i key={k} style={{ background: COL[k] }} initial={{ flex: 0 }} animate={{ flex: r.breakdown[k] || .001 }} transition={{ duration: .9 }} />)}</div>
        {["transport", "hotel", "activities"].map(k => <div key={k} className="row"><span style={{ color: COL[k] }}>{k}</span><b>{pkr(r.breakdown[k])}</b></div>)}
        {r.visa && <div className="row"><span><ShieldCheck size={14} />Visa (Pakistan passport)</span><b>{r.visa}</b></div>}
        {r.cancel_risk != null && <div className="row"><span><ShieldAlert size={14} />Booking cancellation risk</span><b className={r.cancel_risk < .25 ? "ok" : r.cancel_risk < .5 ? "mid" : "bad"}>{r.cancel_risk < .25 ? "Low" : r.cancel_risk < .5 ? "Medium" : "High"} ({Math.round(r.cancel_risk * 100)}%)</b></div>}
        {r.flight_model && f.mode === "plane" && <small className="note">Plane fare from the trained flight model.</small>}
        {plan.length > 0 && <><h2>Suggested days</h2>{plan.map((d, i) => <div key={i} className="row"><span>Day {i + 1}</span><small>{d.map(p => p.name).join(", ")}</small></div>)}</>}
        <h2>Travel agents in {r.agents_city || me.name}</h2>{r.agents_note && <small className="note">{r.agents_note}</small>}{r.agents?.length ? r.agents.map((a, i) => <div key={i} className="row"><span>{a.agent}</span><a className="tel" href={`tel:${a.phone}`}><Phone size={14} />{a.phone}</a></div>) : <small className="note">No agents found.</small>}
        <h2>Hotels in {dest.name}</h2>{r.hotel_contacts?.length ? r.hotel_contacts.map((h, i) => <div key={i} className="row"><span><Hotel size={14} />{h.name}{h.rating ? ` (${h.rating} star)` : ""}{h.address ? <small className="note"> {h.address}</small> : null}</span>{h.phone ? <a className="tel" href={`tel:${h.phone}`}><Phone size={14} />{h.phone}</a> : <small>no phone in data</small>}</div>) : r.hotel ? <div className="row"><span><Hotel size={14} />{r.hotel.name}</span><small>no phone in data</small></div> : <small className="note">No hotels found.</small>}
        {sim.length > 0 && <><h2>Places like {dest.name}</h2><div className="chips">{sim.map(d => <button key={d.name + d.country} onClick={() => { setDest(d); setRes(null); }}>{d.name}<small>{d.country}</small></button>)}</div></>}
        <div className="seg"><button onClick={copy}><Copy size={15} />Copy summary</button><button onClick={() => keep([{ id: Date.now(), dest, f, total: r.breakdown.total }, ...saved].slice(0, 8))}><Bookmark size={15} />Save trip</button></div></motion.div>}
      {res && res[f.mode]?.error && <div className="warn"><TriangleAlert size={16} />{res[f.mode].error}</div>}
      {saved.length > 0 && <><h2>Saved trips</h2>{saved.map(t => <div key={t.id} className="row"><button className="link" onClick={() => { setDest(t.dest); setF(t.f); setRes(null); }}>{t.dest.name}, {t.f.days} days, {pkr(t.total)}</button>
        <button className="link" aria-label="Delete trip" onClick={() => keep(saved.filter(x => x.id !== t.id))}><Trash2 size={14} /></button></div>)}</>}
    </div></aside></main></div>;
}

function parseQuick(t, dests) {
  const s = t.toLowerCase(), f = {}, g = (re) => { const m = s.match(re); return m ? +m[1] : null; };
  const days = g(/(\d+)\s*(?:din|days?|nights?)/), ad = g(/(\d+)\s*(?:log|people|persons?|pax|adults?|travell?ers?)/), ch = g(/(\d+)\s*(?:child|children|kids?|bacch\w*)/);
  if (days) f.days = days; if (ad) f.adults = ad; if (ch != null) f.children = ch;
  f.hotel = ["luxury", "resort", "business", "budget"].find(x => s.includes(x)) || undefined; f.room = ["suite", "deluxe", "standard"].find(x => s.includes(x)) || undefined;
  if (/plane|flight|fly|jahaz/.test(s)) f.mode = "plane"; else if (/train/.test(s)) f.mode = "train"; else if (/\bcar\b|road|drive/.test(s)) f.mode = "car";
  Object.keys(f).forEach(k => f[k] === undefined && delete f[k]);
  return { f, dest: dests.filter(d => s.includes(d.name.toLowerCase())).sort((a, b) => b.name.length - a.name.length)[0] };
}
import { useEffect, useState } from "react";
import { API } from "./config.js"; import { dist } from "./geo.js";
let cache = null, saved = null;
export function useDests() {
  const [dests, setD] = useState(cache || []), [err, setErr] = useState("");
  useEffect(() => { if (cache) return; fetch(API + "/destinations").then(r => r.json()).then(x => { cache = x; setD(x); }).catch(() => setErr("Backend is not running. Start it with python run_backend.py")); }, []);
  return { dests, err };
}
export function useGeo(dests) {
  const [me, setM] = useState(saved), [status, setStatus] = useState(saved ? "ok" : "idle");
  const setMe = c => { saved = c; setM(c); setStatus("ok"); };
  const ask = () => {
    if (!navigator.geolocation) return setStatus("denied"); setStatus("asking");
    navigator.geolocation.getCurrentPosition(p => { const q = { lat: p.coords.latitude, lng: p.coords.longitude };
      setMe(dests.reduce((m, x) => dist(q, x) < dist(q, m) ? x : m, dests[0])); }, () => setStatus("denied"), { timeout: 10000 });
  };
  useEffect(() => { if (status === "idle" && dests.length) ask(); }, [dests, status]);
  return { me, setMe, status, ask };
}

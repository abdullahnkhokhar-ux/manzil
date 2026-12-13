import { useEffect, useState } from "react";
import { API } from "./config.js"; import { nearestCity } from "./geo.js";
let cache = null, saved = null, savedFix = null;
const KEY = "manzil_home";
const stored = () => { try { return JSON.parse(localStorage.getItem(KEY)); } catch { return null; } };
export function useDests() {
  const [dests, setD] = useState(cache || []), [err, setErr] = useState("");
  useEffect(() => { if (cache) return; fetch(API + "/destinations").then(r => r.json()).then(x => { cache = x; setD(x); }).catch(() => setErr("Backend is not running. Start it with python run_backend.py")); }, []);
  return { dests, err };
}
// Finds the user's city from GPS. Only real cities are candidates (never district averages), and we keep how far the nearest city is
// and how accurate the phone or browser said the fix was, so the screen can be honest when the position is only approximate.
export function useGeo(dests) {
  const [me, setM] = useState(saved || stored()), [fix, setFix] = useState(savedFix), [status, setStatus] = useState(me ? "ok" : "idle");
  const setMe = (c, f = null, remember = true) => { saved = c; savedFix = f; setM(c); setFix(f); setStatus("ok"); if (remember) { try { localStorage.setItem(KEY, JSON.stringify(c)); } catch {} } };
  const ask = () => {
    if (!navigator.geolocation) return setStatus("denied"); setStatus("asking");
    navigator.geolocation.getCurrentPosition(p => {
      const q = { lat: p.coords.latitude, lng: p.coords.longitude }, n = nearestCity(q, dests);
      if (!n) return setStatus("denied");
      setMe(n.city, { km: n.km, accuracyKm: p.coords.accuracy / 1000, at: q }, false);   // a GPS guess is not remembered; a city the user picks by hand is
    }, () => setStatus("denied"), { enableHighAccuracy: true, timeout: 15000, maximumAge: 0 });
  };
  useEffect(() => { if (status === "idle" && dests.length) ask(); }, [dests, status]);
  return { me, setMe: c => setMe(c, null, true), status, ask, fix };
}

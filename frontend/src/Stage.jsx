import { useEffect, useMemo, useRef, useState } from "react";
import Globe from "react-globe.gl";
import { renderToStaticMarkup } from "react-dom/server";
import { animate, useReducedMotion } from "framer-motion";
import { Plane, TrainFront, Car } from "lucide-react";
import { buildRoute } from "./geo.js"; import { useTheme } from "./theme.js";
const LM = { plane: "#1E6FD9", train: "#D97A00", car: "#E0364F" };
const M = { plane: [Plane, "#4CC9F0"], train: [TrainFront, "#FFB84D"], car: [Car, "#FF6B81"] };
export default function Stage({ me, dest, mode }) {
  const reduce = useReducedMotion(), g = useRef(), box = useRef(), light = useTheme() === "light";
  const [size, setSize] = useState({ w: 500, h: 500 }), [route, setRoute] = useState(null), [prog, setProg] = useState(0);
  useEffect(() => { const ro = new ResizeObserver(([e]) => setSize({ w: e.contentRect.width, h: e.contentRect.height })); ro.observe(box.current); return () => ro.disconnect(); }, []);
  useEffect(() => { const c = g.current?.controls(); if (c) { c.autoRotate = !reduce && !dest; c.autoRotateSpeed = 0.6; c.enableZoom = false; } }, [dest, reduce, size]);
  useEffect(() => { if (me && !dest) g.current?.pointOfView({ lat: me.lat, lng: me.lng, altitude: 1.8 }, reduce ? 0 : 1600); }, [me, dest, reduce]);
  useEffect(() => {
    setRoute(null); setProg(0); if (!me || !dest) return; let off = false, c;
    buildRoute(mode, me, dest).then(r => { if (off) return; setRoute(r); if (!r.ok) return;
      g.current?.pointOfView({ lat: (me.lat + dest.lat) / 2, lng: (me.lng + dest.lng) / 2, altitude: mode === "car" ? 0.9 : 2.2 }, reduce ? 0 : 1500);
      if (reduce) return setProg(1); c = animate(0, 1, { duration: mode === "plane" ? 4 : 6, delay: 1.2, ease: "easeInOut", onUpdate: setProg }); });
    return () => { off = true; c?.stop(); };
  }, [me, dest, mode]);
  const [I, dark] = M[mode] || M.car, color = light ? LM[mode] || dark : dark;
  const at = useMemo(() => route?.ok ? route.pts[Math.min(route.pts.length - 1, Math.floor(prog * (route.pts.length - 1)))] : null, [route, prog]);
  const trail = useMemo(() => route?.ok ? [route.pts.slice(0, Math.max(2, Math.floor(prog * route.pts.length)))] : [], [route, prog]);
  const pin = (p, c) => ({ lat: p.lat, lng: p.lng, html: `<div class="pin" style="--c:${c}"><i></i></div>` });
  const html = [...(me ? [pin(me, "#2EE6A8")] : []), ...(dest ? [pin(dest, color)] : []),
    ...(at && prog < 1 ? [{ lat: at[0], lng: at[1], alt: at[2], html: `<div class="veh" style="--c:${color}">${renderToStaticMarkup(<I size={22} color={color} strokeWidth={2.2} />)}</div>` }] : [])];
  const cap = !me ? "Waiting for your location" : !dest ? `You are in ${me.name}, ${me.country}` : !route ? "Finding the route..." : route.ok ? `${mode} to ${dest.name}: ${Math.round(route.km).toLocaleString()} km` : route.why;
  return <section className="stage" ref={box}><div className="halo" />
    <Globe ref={g} width={size.w} height={size.h} backgroundColor="rgba(0,0,0,0)" globeImageUrl={light ? "//unpkg.com/three-globe/example/img/earth-blue-marble.jpg" : "//unpkg.com/three-globe/example/img/earth-night.jpg"}
      bumpImageUrl="//unpkg.com/three-globe/example/img/earth-topology.png" atmosphereColor={light ? "#5B8CFF" : "#2EE6A8"} atmosphereAltitude={0.22}
      pathsData={trail} pathPointLat={p => p[0]} pathPointLng={p => p[1]} pathPointAlt={p => p[2]} pathColor={() => [color + "22", color]} pathStroke={mode === "car" ? 1.6 : 1.2} pathTransitionDuration={0}
      htmlElementsData={html} htmlLat="lat" htmlLng="lng" htmlAltitude={d => d.alt || 0.01} htmlElement={d => { const e = document.createElement("div"); e.innerHTML = d.html; return e.firstChild; }}
      ringsData={me ? [{ lat: me.lat, lng: me.lng }] : []} ringColor={() => "#2EE6A8"} ringMaxRadius={4} ringPropagationSpeed={2} ringRepeatPeriod={1400} />
    <div className="bubble" key={cap}>{cap}</div></section>;
}

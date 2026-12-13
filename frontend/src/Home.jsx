import Globe from "react-globe.gl";
import { motion } from "framer-motion"; import { useTheme } from "./theme.js";
import { Wallet, MapPinned, BrainCircuit, Phone, ArrowRight, Route, BarChart3, ShieldCheck } from "lucide-react";
const ARCS = [[33.68,73.05,35.3,75.63],[33.68,73.05,25.2,55.27],[33.68,73.05,51.51,-0.13],[31.52,74.36,41.01,28.98]].map(([a,b,c,d])=>({sLat:a,sLng:b,eLat:c,eLng:d}));
const FEATS = [
  [MapPinned, "Plan a trip", "Choose a destination, who is travelling, how long, the hotel and room type. Get a price range in rupees and phone numbers of agents and hotels in that city."],
  [Wallet, "Discover", "Give a budget, adults, children and how you want to travel. Manzil suggests places inside or outside Pakistan that fit."],
  [BrainCircuit, "Insights", "See how the price models were trained: accuracy, precision, recall, F1, R2, network layers, activation functions and the confusion matrix."],
  [Phone, "Real contacts", "Agent and hotel phone numbers come from your datasets, not from guesses."]];
const STEPS = ["Tell Manzil where you are going and who is coming.", "Pick hotel type, room type and how you will travel.", "Get a price bracket in PKR, tourist spots, visa rules and people to call."];
export default function Home({ go }) {
  const light = useTheme() === "light";
  return <div className="home">
    <section className="hero">
      <motion.div initial={{ opacity: 0, y: 18 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: .7 }}>
        <h1>Plan Pakistan and the world, priced in rupees.</h1>
        <p>Manzil is a travel planner built for the Pakistani market. It predicts trip costs with machine learning, shows the route on a globe, and gives you the numbers to call.</p>
        <div className="ctas"><button className="cta grad" onClick={() => go("plan")}>Plan a trip<ArrowRight size={16} /></button>
          <button className="ghost" onClick={() => go("discover")}>Discover places for my budget</button></div>
      </motion.div>
      <div className="heroglobe"><div className="halo" /><Globe width={Math.min(460, window.innerWidth - 40)} height={Math.min(460, window.innerWidth - 40)} backgroundColor="rgba(0,0,0,0)" globeImageUrl={light ? "//unpkg.com/three-globe/example/img/earth-blue-marble.jpg" : "//unpkg.com/three-globe/example/img/earth-night.jpg"}
        atmosphereColor={light ? "#5B8CFF" : "#2EE6A8"} atmosphereAltitude={0.22} arcsData={ARCS} arcStartLat="sLat" arcStartLng="sLng" arcEndLat="eLat" arcEndLng="eLng"
        arcColor={() => ["#2EE6A8", "#4CC9F0"]} arcDashLength={0.4} arcDashGap={0.2} arcDashAnimateTime={2600} arcStroke={0.5}
        onGlobeReady={() => {}} ref={r => { const c = r?.controls(); if (c) { c.autoRotate = true; c.autoRotateSpeed = 0.7; c.enableZoom = false; r.pointOfView({ lat: 30, lng: 70, altitude: 2.1 }); } }} /></div>
    </section>
    <section className="sec"><h2 className="h2">What Manzil does</h2>
      <div className="grid4">{FEATS.map(([I, t, d]) => <div key={t} className="card glass"><I size={24} color="#2EE6A8" /><h3>{t}</h3><p>{d}</p></div>)}</div></section>
    <section className="sec"><h2 className="h2">How it works</h2>
      <ol className="steps">{STEPS.map((s, i) => <li key={i} className="glass"><b>{i + 1}</b>{s}</li>)}</ol></section>
    <section className="sec split"><div><h2 className="h2">Built on real data</h2>
      <p>Hotels, bookings, tourist places, visa rules, passport rankings, flight fares and travel agents are loaded from your datasets. Anything not in the data, such as per-kilometre transport rates, is marked as an assumption you can change.</p></div>
      <div className="stack"><div className="row"><span><Route size={16} />Routes by plane, train and car</span></div><div className="row"><span><ShieldCheck size={16} />Visa rules for a Pakistani passport</span></div>
        <div className="row"><span><BarChart3 size={16} />Models compared openly in Insights</span></div>
        <button className="ghost" onClick={() => go("insights")}>See the models</button></div></section>
  </div>;
}

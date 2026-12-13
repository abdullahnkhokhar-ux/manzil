import { useEffect, useState } from "react";
import { Compass, Sun, Moon, ArrowRight } from "lucide-react";
import Home from "./Home.jsx"; import Discover from "./Discover.jsx"; import PlanTrip from "./PlanTrip.jsx"; import Insights from "./Insights.jsx"; import Lab from "./Lab.jsx";
const NAV = [["plan", "Plan a trip"], ["discover", "Discover"], ["insights", "Insights"], ["lab", "Course Lab"]];
export default function Root() {
  const [view, setView] = useState("home"), [theme, setTheme] = useState(() => { try { return localStorage.getItem("manzil_theme") || (matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark"); } catch { return "dark"; } });
  useEffect(() => { document.documentElement.dataset.theme = theme; try { localStorage.setItem("manzil_theme", theme); } catch {} }, [theme]);
  return <>
    <nav className="top"><div className="topin">
      <button className="logo" onClick={() => setView("home")}><span className="mark"><Compass size={20} /></span>Manzil</button>
      <div className="links">{NAV.map(([k, l]) => <button key={k} className={view === k ? "on" : ""} onClick={() => setView(k)}>{l}</button>)}</div>
      <button className="icon" aria-label="Toggle theme" onClick={() => setTheme(t => t === "dark" ? "light" : "dark")}>{theme === "dark" ? <Sun size={18} /> : <Moon size={18} />}</button>
      <button className="cta grad" onClick={() => setView("plan")}>Plan a trip<ArrowRight size={16} /></button>
    </div></nav>
    {view === "home" && <Home go={setView} />}
    {view === "plan" && <PlanTrip />}
    {view === "discover" && <Discover />}
    {view === "insights" && <Insights />}
    {view === "lab" && <Lab />}
  </>;
}

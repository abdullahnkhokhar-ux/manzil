import { useEffect, useState } from "react";
const read = () => (document.documentElement.dataset.theme === "light" ? "light" : "dark");
export function useTheme() {
  const [t, setT] = useState(read);
  useEffect(() => { const o = new MutationObserver(() => setT(read())); o.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] }); return () => o.disconnect(); }, []);
  return t;
}
export function useChartColors() {
  const [t, setT] = useState(read);
  useEffect(() => { const o = new MutationObserver(() => setT(read())); o.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] }); return () => o.disconnect(); }, []);
  const l = t === "light";
  return { axis: l ? "#55608a" : "#A3AED0", grid: l ? "#0b102614" : "#ffffff14",
    tip: { contentStyle: { background: l ? "#ffffff" : "#151D3F", border: `1px solid ${l ? "#0b102622" : "#ffffff22"}`, borderRadius: 10, color: l ? "#0B1026" : "#F4F7FF" } } };
}

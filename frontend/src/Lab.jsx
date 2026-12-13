import { useChartColors } from "./theme.js";
import { useEffect, useState } from "react";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, ScatterChart, Scatter, Legend } from "recharts";
import { Terminal } from "lucide-react";
import { API } from "./config.js";
const pc = n => (n * 100).toFixed(1) + "%", COL = ["#2EE6A8", "#4CC9F0", "#FFB84D"];
export default function Lab() {
  const [m, setM] = useState(null), [by, setBy] = useState("label");
  const C = useChartColors(), tip = C.tip;
  useEffect(() => { fetch(API + "/insights").then(r => r.json()).then(setM).catch(() => setM({})); }, []);
  if (!m) return <div className="page"><div className="skeleton" /></div>;
  const L = m.lab;
  if (!L) return <div className="page"><div className="glass empty"><Terminal size={28} color="#2EE6A8" /><h2>No lab results yet</h2><p>Train the models, then reload:</p><code>python backend/train.py</code></div></div>;
  const rows = [...L.classifiers].sort((a, b) => b.cv - a.cv);
  return <div className="ins">
    <h1 className="h2 full ctr">Course Lab: Iris dataset</h1>
    <p className="note full ctr">Ten classifiers on the Iris flowers (5-fold cross-validation), then PCA and clustering with K-means and EM. These are the classroom algorithms from the course plan.</p>
    <div className="glass full"><h2>Classifier comparison (cross-validated accuracy)</h2>
      <ResponsiveContainer height={320}><BarChart data={rows} layout="vertical"><CartesianGrid stroke={C.grid} /><XAxis type="number" domain={[0.8, 1]} stroke={C.axis} /><YAxis type="category" dataKey="model" width={150} stroke={C.axis} fontSize={11} />
        <Tooltip {...tip} formatter={v => pc(v)} /><Bar dataKey="cv" name="CV accuracy" fill="#2EE6A8" radius={[0, 6, 6, 0]} /></BarChart></ResponsiveContainer>
      {rows.map(r => <div key={r.model} className="row"><span>{r.model}</span><small>CV {pc(r.cv)} (+/- {pc(r.cv_std)}), test {pc(r.test)}, F1 {pc(r.f1)}</small></div>)}</div>
    <div className="glass full"><h2>PCA: Iris flattened to two dimensions</h2>
      <p className="note">The two components keep {pc(L.pca_var[0] + L.pca_var[1])} of the variance ({pc(L.pca_var[0])} and {pc(L.pca_var[1])}). Colour by:</p>
      <div className="seg">{[["label", "True species"], ["kmeans", "K-means"], ["em", "EM (Gaussian mixture)"]].map(([k, l]) => <button key={k} className={by === k ? "on" : ""} onClick={() => setBy(k)}>{l}</button>)}</div>
      <ResponsiveContainer height={340}><ScatterChart><CartesianGrid stroke={C.grid} /><XAxis type="number" dataKey="x" name="PC1" stroke={C.axis} /><YAxis type="number" dataKey="y" name="PC2" stroke={C.axis} /><Tooltip {...tip} /><Legend />
        {[0, 1, 2].map(k => <Scatter key={k} name={by === "label" ? L.classes[k] : "Cluster " + (k + 1)} data={L.points.filter(p => p[by] === k)} fill={COL[k]} />)}</ScatterChart></ResponsiveContainer>
      <div className="grid4"><div className="glass stat"><small>K-means silhouette</small><b>{L.silhouette.kmeans.toFixed(3)}</b></div><div className="glass stat"><small>EM silhouette</small><b>{L.silhouette.em.toFixed(3)}</b></div></div>
      <p className="note">A higher silhouette means tighter, better separated clusters. Compare the two colourings against the true species to judge the quality of each clustering.</p></div>
  </div>;
}

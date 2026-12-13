import { useChartColors } from "./theme.js";
import { useEffect, useState } from "react";
import { LineChart, Line, ScatterChart, Scatter, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer, ReferenceLine } from "recharts";
import { Terminal } from "lucide-react";
import Extra from "./InsightsExtra.jsx";
import { API } from "./config.js";
const pkr = n => "PKR " + Math.round(n).toLocaleString(), pc = n => (n * 100).toFixed(1) + "%";
const Card = ({ t, v }) => <div className="glass stat"><small>{t}</small><b>{v}</b></div>;
function Arch({ a }) {
  const L = [a.inputs, ...a.hidden, 1]; const nm = ["Input", ...a.hidden.map((_, i) => "Hidden " + (i + 1)), "Output"];
  return <div className="arch">{L.map((n, i) => <div key={i} className="layer"><div className="dots">{Array.from({ length: Math.min(n, 8) }, (_, j) => <i key={j} />)}</div><b>{n}</b><small>{nm[i]}</small></div>)}</div>;
}
export default function Insights() {
  const [m, setM] = useState(null), [ci, setCi] = useState(0);
  const CC = useChartColors(), tip = CC.tip;
  useEffect(() => { fetch(API + "/insights").then(r => r.json()).then(setM).catch(() => setM({ error: 1 })); }, []);
  if (!m) return <div className="page"><div className="skeleton" /></div>;
  if (m.error || !m.ann) return <div className="page"><div className="glass empty"><Terminal size={28} color="#2EE6A8" />
    <h2>No trained models yet</h2><p>{m.error ? "The backend is not running." : "Train the models, then reload this page:"}</p><code>python backend/train.py</code></div></div>;
  const R = m.regression, ann = R.find(r => r.model === "ANN (ReLU)"), bR = R.find(r => r.model === m.best), C = m.classification[ci], cl = m.classes, mx = Math.max(...C.confusion.flat());
  const loss = m.ann.loss_curve.map((v, i) => ({ epoch: i + 1, relu: v, tanh: m.ann_tanh.loss_curve[i], val: m.ann.val_curve[i] }));
  const lim = Math.max(...m.scatter.map(s => Math.max(s.actual, s.pred)));
  return <div className="ins">
    <h1 className="h2 full ctr">Model insights</h1>
    <p className="note full ctr">Trained on {m.meta.rows.toLocaleString()} rows of {m.meta.source} ({m.meta.train.toLocaleString()} train, {m.meta.test.toLocaleString()} test). Prices are per room night in PKR, converted at {m.meta.eur_pkr} PKR per EUR (an assumption). Best price model, picked on a separate validation set: {m.best}.{m.tuning ? ` The boosting model was tuned over ${m.tuning.tried} settings.` : ""}</p>
    <div className="grid4 full"><Card t="ANN R2" v={ann.r2.toFixed(3)} /><Card t="ANN MAE" v={pkr(ann.mae)} /><Card t="ANN RMSE" v={pkr(ann.rmse)} />{bR.within10 != null && <><Card t={`${m.best} R2`} v={bR.r2.toFixed(3)} /><Card t="Within 10% of price" v={pc(bR.within10)} /><Card t="Within 20% of price" v={pc(bR.within20)} /></>}
      <Card t="Bracket accuracy (ANN)" v={pc(m.classification.at(-1).accuracy)} /></div>
    <div className="glass"><h2>Price models compared (R2, higher is better)</h2><ResponsiveContainer height={240}><BarChart data={R}><CartesianGrid stroke={CC.grid} /><XAxis dataKey="model" stroke={CC.axis} fontSize={11} interval={0} /><YAxis stroke={CC.axis} /><Tooltip {...tip} formatter={(v, n) => n === "r2" ? v.toFixed(3) : pkr(v)} /><Bar dataKey="r2" fill="#2EE6A8" radius={[6, 6, 0, 0]} /></BarChart></ResponsiveContainer></div>
    <div className="glass"><h2>Neural network</h2><Arch a={m.ann} />
      <div className="kv">{[["Hidden layers", m.ann.hidden.length + " (" + m.ann.hidden.join(", ") + " neurons)"], ["Activation", m.ann.activation + " (compared with " + m.ann_tanh.activation + ")"], ["Solver", m.ann.solver], ["Epochs run", m.ann.iterations], ["Parameters", m.ann.n_params.toLocaleString()], ["Input features", m.ann.inputs]].map(([k, v]) => <div key={k} className="row"><span>{k}</span><b>{v}</b></div>)}</div></div>
    <div className="glass"><h2>Training loss: ReLU vs tanh</h2><ResponsiveContainer height={260}><LineChart data={loss}><CartesianGrid stroke={CC.grid} /><XAxis dataKey="epoch" stroke={CC.axis} /><YAxis stroke={CC.axis} /><Tooltip {...tip} /><Legend />
      <Line dataKey="relu" name="ReLU loss" stroke="#2EE6A8" dot={false} strokeWidth={2} /><Line dataKey="tanh" name="tanh loss" stroke="#FFB84D" dot={false} strokeWidth={2} /></LineChart></ResponsiveContainer></div>
    <div className="glass"><h2>Actual vs predicted price, best model (hover a point)</h2><ResponsiveContainer height={340}><ScatterChart><CartesianGrid stroke={CC.grid} /><XAxis type="number" dataKey="actual" name="Actual" stroke={CC.axis} tickFormatter={v => Math.round(v / 1000) + "k"} /><YAxis type="number" dataKey="pred" name="Predicted" stroke={CC.axis} tickFormatter={v => Math.round(v / 1000) + "k"} />
      <Tooltip {...tip} cursor={{ strokeDasharray: "3 3" }} formatter={v => pkr(v)} /><ReferenceLine segment={[{ x: 0, y: 0 }, { x: lim, y: lim }]} stroke="#FF6B81" strokeDasharray="5 5" /><Scatter data={m.scatter} fill="#4CC9F0" /></ScatterChart></ResponsiveContainer></div>
    <div className="glass full"><h2>Price bracket classifier</h2><div className="seg">{m.classification.map((c, i) => <button key={c.model} className={ci === i ? "on" : ""} onClick={() => setCi(i)}>{c.model}</button>)}</div>
      <div className="grid4"><Card t="Accuracy" v={pc(C.accuracy)} /><Card t="Precision" v={pc(C.precision)} /><Card t="Recall" v={pc(C.recall)} /><Card t="F1" v={pc(C.f1)} /></div>
      <h2>Confusion matrix</h2><div className="cm" style={{ gridTemplateColumns: `80px repeat(${cl.length},1fr)` }}><span />{cl.map(c => <b key={c}>Pred {c}</b>)}
        {C.confusion.map((row, i) => [<b key={"l" + i}>True {cl[i]}</b>, ...row.map((v, j) => <div key={i + "-" + j} title={v} style={{ background: `rgba(46,230,168,${0.12 + 0.8 * v / mx})`, color: v / mx > .5 ? "#0B1026" : "var(--snow)" }}>{v}</div>)])}</div>
      <h2>Per class</h2>{cl.map(c => <div key={c} className="row"><span>{c}</span><small>precision {pc(C.report[c].precision)}, recall {pc(C.report[c]["recall"])}, F1 {pc(C.report[c]["f1-score"])}</small></div>)}</div>
    <div className="glass full"><h2>What drives the price (Random Forest)</h2><ResponsiveContainer height={300}><BarChart data={m.importance.map(r => ({ ...r, feature: r.feature.replace(/^(n|c)__/, "") }))} layout="vertical"><XAxis type="number" stroke={CC.axis} /><YAxis type="category" dataKey="feature" width={120} stroke={CC.axis} fontSize={11} /><Tooltip {...tip} /><Bar dataKey="value" fill="#FFB84D" radius={[0, 6, 6, 0]} /></BarChart></ResponsiveContainer></div>
    <Extra m={m} />
  </div>;
}

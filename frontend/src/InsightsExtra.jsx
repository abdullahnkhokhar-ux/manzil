import { useChartColors } from "./theme.js";
import { LineChart, Line, ScatterChart, Scatter, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, ReferenceLine } from "recharts";
const pkr = n => "PKR " + Math.round(n).toLocaleString(), pc = n => (n * 100).toFixed(1) + "%";
const Card = ({ t, v }) => <div className="glass stat"><small>{t}</small><b>{v}</b></div>;
export default function Extra({ m }) {
  const C = useChartColors(), tip = C.tip;
  const c = m.cancel, f = m.flight, s = m.seasonality, bc = c && c.models.find(x => x.model === c.best), fb = f && f.models.find(x => x.model === f.best);
  return <>
    {f && <div className="glass full"><h2>Flight fare model</h2>
      <p className="note">Trained on Indian domestic fares (converted at {f.inr_pkr} PKR per INR) to learn how fares change with distance and days booked ahead. Plan a trip uses it for the booking-ahead effect only. Price levels come from fares reported in Pakistani news and from data/raw/pakistan_transport.csv. Best model: {f.best}.</p>
      <div className="grid4"><Card t="R2" v={fb.r2.toFixed(3)} /><Card t="MAE" v={pkr(fb.mae)} /><Card t="RMSE" v={pkr(fb.rmse)} /></div>
      <ResponsiveContainer height={300}><ScatterChart><CartesianGrid stroke={C.grid} /><XAxis type="number" dataKey="actual" name="Actual" stroke={C.axis} tickFormatter={v => Math.round(v / 1000) + "k"} /><YAxis type="number" dataKey="pred" name="Predicted" stroke={C.axis} tickFormatter={v => Math.round(v / 1000) + "k"} />
        <Tooltip {...tip} formatter={v => pkr(v)} /><Scatter data={f.scatter} fill="#4CC9F0" /></ScatterChart></ResponsiveContainer></div>}
    {c && <div className="glass full"><h2>Booking cancellation risk</h2>
      <p className="note">{pc(c.rate)} of bookings in the data were cancelled. Best model: {c.best}.</p>
      <div className="grid4"><Card t="Accuracy" v={pc(bc.accuracy)} /><Card t="Precision" v={pc(bc.precision)} /><Card t="Recall" v={pc(bc.recall)} /><Card t="F1" v={pc(bc.f1)} /><Card t="ROC AUC" v={bc.auc.toFixed(3)} /></div>
      <h2>Confusion matrix</h2><div className="cm2"><span />{["Pred kept", "Pred cancelled"].map(x => <b key={x}>{x}</b>)}
        {bc.confusion.map((row, i) => [<b key={"l" + i}>{i ? "True cancelled" : "True kept"}</b>, ...row.map((v, j) => <div key={i + j} style={{ background: `rgba(46,230,168,${0.12 + 0.8 * v / Math.max(...bc.confusion.flat())})`, color: v / Math.max(...bc.confusion.flat()) > .5 ? "#0B1026" : "var(--snow)" }}>{v}</div>)])}</div>
      <h2>ROC curve</h2><ResponsiveContainer height={280}><LineChart data={c.roc}><CartesianGrid stroke={C.grid} /><XAxis dataKey="fpr" type="number" domain={[0, 1]} stroke={C.axis} /><YAxis stroke={C.axis} domain={[0, 1]} /><Tooltip {...tip} />
        <ReferenceLine segment={[{ x: 0, y: 0 }, { x: 1, y: 1 }]} stroke="#FF6B81" strokeDasharray="5 5" /><Line dataKey="tpr" name="True positive rate" stroke="#2EE6A8" dot={false} strokeWidth={2} /></LineChart></ResponsiveContainer>
      {c.models.map(r => <div key={r.model} className="row"><span>{r.model}</span><small>accuracy {pc(r.accuracy)}, F1 {pc(r.f1)}, AUC {r.auc.toFixed(3)}</small></div>)}</div>}
    {s?.length > 0 && <div className="glass full"><h2>When people travel (trips per month in your data)</h2><ResponsiveContainer height={260}><BarChart data={s}><CartesianGrid stroke={C.grid} /><XAxis dataKey="month" stroke={C.axis} fontSize={11} interval={0} angle={-30} textAnchor="end" height={55} /><YAxis stroke={C.axis} /><Tooltip {...tip} /><Bar dataKey="trips" fill="#4CC9F0" radius={[6, 6, 0, 0]} /></BarChart></ResponsiveContainer></div>}
  </>;
}

"""Trains price (regression) and price-bracket (classification) models on hotel_bookings.csv. Run: python backend/train.py"""
import json, joblib, numpy as np, pandas as pd
from pathlib import Path
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler, OneHotEncoder
from sklearn.compose import ColumnTransformer
from sklearn.neural_network import MLPRegressor, MLPClassifier
from sklearn.ensemble import RandomForestRegressor, RandomForestClassifier, HistGradientBoostingRegressor, HistGradientBoostingClassifier
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.metrics import r2_score, mean_absolute_error, mean_squared_error, accuracy_score, precision_recall_fscore_support, confusion_matrix, classification_report

ROOT = Path(__file__).resolve().parent.parent; EUR_PKR = 330  # assumption, keep equal to trip.py
df = pd.read_csv(ROOT / "data/raw/hotel_bookings.csv"); raw = df.copy()
df["children"] = df["children"].fillna(0); df["nights"] = df.stays_in_weekend_nights + df.stays_in_week_nights
df = df[(df.adr > 10) & (df.adr < 400) & (df.nights > 0) & (df.nights <= 21)].copy()
df["weekend_share"] = df.stays_in_weekend_nights / df.nights; df = df.sample(frac=1, random_state=42)
df["country"] = df["country"].fillna("Other") if "country" in df else "Other"
top = df["country"].value_counts().index[:25]; df["country"] = df["country"].where(df["country"].isin(top), "Other")
CAT = [c for c in ["hotel", "reserved_room_type", "meal", "market_segment", "distribution_channel", "customer_type", "deposit_type", "country", "arrival_date_month"] if c in df.columns]
NUM = [c for c in ["adults", "children", "babies", "nights", "lead_time", "weekend_share", "arrival_date_week_number", "arrival_date_year", "total_of_special_requests", "required_car_parking_spaces", "is_repeated_guest"] if c in df.columns]
DEF = {**{c: df[c].mode()[0] for c in CAT}, **{c: float(df[c].median()) for c in NUM}}
if "arrival_date_year" in NUM: DEF["arrival_date_year"] = float(df["arrival_date_year"].max())   # predict at the latest price level
import sys, time
FAST = "--fast" in sys.argv; T0 = time.time()   # --fast: smaller and quicker, for a first test
if FAST: df = df.sample(n=min(40000, len(df)), random_state=1)
y = df.adr * EUR_PKR; cls = pd.qcut(y, 3, labels=["Budget", "Standard", "Luxury"]).astype(str)
Xtr, Xte, ytr, yte, ctr, cte = train_test_split(df[CAT + NUM], y, cls, test_size=0.2, random_state=42)
Xtr, Xva, ytr, yva, ctr, cva = train_test_split(Xtr, ytr, ctr, test_size=0.125, random_state=7)   # validation set: used only to choose the best model
pre = ColumnTransformer([("n", StandardScaler(), NUM), ("c", OneHotEncoder(handle_unknown="ignore", sparse_output=False), CAT)])
A, V, B = pre.fit_transform(Xtr), pre.transform(Xva), pre.transform(Xte); names = list(pre.get_feature_names_out()); mu, sd = float(ytr.mean()), float(ytr.std())

def info(m): return dict(hidden=list(m.hidden_layer_sizes), activation=m.activation, solver=m.solver, iterations=int(m.n_iter_), inputs=A.shape[1],
    n_params=int(sum(c.size for c in m.coefs_) + sum(i.size for i in m.intercepts_)), loss_curve=[round(x, 4) for x in m.loss_curve_],
    val_curve=[round(x, 4) for x in getattr(m, "validation_scores_", None) or []])
mlp = lambda act: MLPRegressor(hidden_layer_sizes=(128, 64, 32), activation=act, solver="adam", alpha=1e-4, early_stopping=True, n_iter_no_change=15, max_iter=300, random_state=42)
def predict(m, X, scale=None, lg=False):
    p = m.predict(X)
    if scale: p = p * scale[1] + scale[0]
    return np.expm1(p) if lg else p

# 1) random search for the boosting model (raw or log price), judged on the validation set
rs = np.random.RandomState(0); best_g = None
for i in range(4 if FAST else 10):
    cfg = dict(learning_rate=float(rs.choice([0.03, 0.05, 0.08, 0.12])), max_leaf_nodes=int(rs.choice([31, 48, 64, 96])), min_samples_leaf=int(rs.choice([10, 20, 40])), l2_regularization=float(rs.choice([0, 1, 5])), max_iter=600)
    lg = bool(rs.randint(2)); g = HistGradientBoostingRegressor(early_stopping=True, n_iter_no_change=30, random_state=42, **cfg).fit(A, np.log1p(ytr) if lg else ytr)
    vm = mean_absolute_error(yva, predict(g, V, None, lg)); print(f"search {i + 1}: validation MAE {vm:.0f}  log_price={lg}  {cfg}  ({time.time() - T0:.0f}s)", flush=True)
    if best_g is None or vm < best_g[0]: best_g = (vm, cfg, lg, g)
out = dict(meta=dict(rows=len(df), train=len(Xtr), test=len(Xte), currency="PKR", eur_pkr=EUR_PKR, source="hotel_bookings.csv"), regression=[], classification=[], classes=["Budget", "Standard", "Luxury"],
           tuning=dict(tried=i + 1, best_val_mae=best_g[0], params=best_g[1], log_price=best_g[2]))
# 2) the other models
S = (mu, sd); fitted = {"Gradient Boosting (tuned)": dict(model=best_g[3], scale=None, log=best_g[2])}
regs = {"Linear Regression": LinearRegression(), "Random Forest": RandomForestRegressor(n_estimators=60 if FAST else 150, max_depth=22, min_samples_leaf=2, n_jobs=-1, random_state=42), "ANN (ReLU)": mlp("relu"), "ANN (tanh)": mlp("tanh")}
for n, m in regs.items():
    ann = n.startswith("ANN"); print("training", n, f"({time.time() - T0:.0f}s)", flush=True)
    m.fit(A, (ytr - mu) / sd if ann else ytr); fitted[n] = dict(model=m, scale=S if ann else None, log=False)
fitted["Ensemble (RF + GB + ANN)"] = dict(members=[fitted[k] for k in ("Random Forest", "Gradient Boosting (tuned)", "ANN (ReLU)")])
# 3) evaluate everything on the untouched test set
pv, pt = {}, {}
for n, f in fitted.items():
    ms = f.get("members") or [f]
    pv[n] = np.mean([predict(x["model"], V, x["scale"], x["log"]) for x in ms], axis=0); pt[n] = np.mean([predict(x["model"], B, x["scale"], x["log"]) for x in ms], axis=0)
    p = pt[n]; rel = np.abs(p - yte.values) / yte.values
    out["regression"].append(dict(model=n, r2=r2_score(yte, p), mae=mean_absolute_error(yte, p), rmse=mean_squared_error(yte, p) ** .5, within10=float((rel <= .1).mean()), within20=float((rel <= .2).mean()), val_mae=float(mean_absolute_error(yva, pv[n]))))
out["ann"] = info(fitted["ANN (ReLU)"]["model"]); out["ann_tanh"] = info(fitted["ANN (tanh)"]["model"])
out["importance"] = sorted([dict(feature=f, value=float(v)) for f, v in zip(names, fitted["Random Forest"]["model"].feature_importances_)], key=lambda r: -r["value"])[:10]
best = min(out["regression"], key=lambda r: r["val_mae"])["model"]; out["best"] = best   # chosen on validation data, reported on test data
idx = np.random.RandomState(1).choice(len(yte), 300, replace=False)
out["scatter"] = [dict(actual=round(float(yte.iloc[i])), pred=round(float(pt[best][i]))) for i in idx]
mem = fitted[best].get("members") or [fitted[best]]
joblib.dump(dict(pre=pre, members=[dict(model=x["model"], scale=x["scale"], log=x["log"]) for x in mem], name=best, defaults=DEF, cols=CAT + NUM), ROOT / "models/price_ann.joblib")
clfs = {"Logistic Regression": LogisticRegression(max_iter=300), "Random Forest": RandomForestClassifier(n_estimators=120, max_depth=18, n_jobs=-1, random_state=42),
        "Gradient Boosting": HistGradientBoostingClassifier(max_iter=200, random_state=42),
        "ANN (ReLU)": MLPClassifier(hidden_layer_sizes=(128, 64, 32), solver="adam", early_stopping=True, n_iter_no_change=15, max_iter=300, random_state=42)}
for n, m in clfs.items():
    print("training classifier", n, flush=True); m.fit(A, ctr); p = m.predict(B); pr, rc, f1, _ = precision_recall_fscore_support(cte, p, average="macro")
    out["classification"].append(dict(model=n, accuracy=accuracy_score(cte, p), precision=pr, recall=rc, f1=f1,
        confusion=confusion_matrix(cte, p, labels=out["classes"]).tolist(), report=classification_report(cte, p, output_dict=True)))

import warnings; warnings.filterwarnings("ignore")
from sklearn.metrics import roc_curve, roc_auc_score, silhouette_score, f1_score
INR_PKR = 3.3  # assumption, keep equal to nothing else: used only to convert Indian fares to PKR
RAWD = ROOT / "data/raw"; MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
def safe(name):
    def deco(fn):
        try: fn(); print("done:", name, flush=True)
        except Exception as e: print(f"SKIPPED {name}: {e!r}", flush=True)
        return fn
    return deco

@safe("cancellation risk")
def _():
    d = raw.copy(); d["children"] = d["children"].fillna(0); d["nights"] = d.stays_in_weekend_nights + d.stays_in_week_nights
    d = d[d.nights > 0].copy(); d["weekend_share"] = d.stays_in_weekend_nights / d.nights; d = d.sample(n=min(80000, len(d)), random_state=42)
    cc = ["hotel", "deposit_type", "market_segment", "customer_type"]
    cn = ["lead_time", "previous_cancellations", "adults", "children", "nights", "total_of_special_requests", "booking_changes", "weekend_share"]
    a, b, ya, yb = train_test_split(d[cc + cn], d.is_canceled, test_size=0.2, random_state=42, stratify=d.is_canceled)
    cpre = ColumnTransformer([("n", StandardScaler(), cn), ("c", OneHotEncoder(handle_unknown="ignore", sparse_output=False), cc)]); A2, B2 = cpre.fit_transform(a), cpre.transform(b)
    ms = {"Logistic Regression": LogisticRegression(max_iter=300), "Random Forest": RandomForestClassifier(n_estimators=120, max_depth=18, n_jobs=-1, random_state=42),
          "Gradient Boosting": HistGradientBoostingClassifier(max_iter=250, random_state=42)}
    res, fit_ = [], {}
    for n, m in ms.items():
        m.fit(A2, ya); p = m.predict(B2); pr = m.predict_proba(B2)[:, 1]; P_, R_, F_, _s = precision_recall_fscore_support(yb, p, average="binary")
        res.append(dict(model=n, accuracy=accuracy_score(yb, p), precision=P_, recall=R_, f1=F_, auc=roc_auc_score(yb, pr), confusion=confusion_matrix(yb, p).tolist())); fit_[n] = (m, pr)
    best = max(res, key=lambda r: r["auc"])["model"]; fpr, tpr, _t = roc_curve(yb, fit_[best][1]); k = np.linspace(0, len(fpr) - 1, 60).astype(int)
    out["cancel"] = dict(models=res, best=best, rate=float(d.is_canceled.mean()), roc=[dict(fpr=round(float(fpr[i]), 4), tpr=round(float(tpr[i]), 4)) for i in k])
    joblib.dump(dict(pre=cpre, model=fit_[best][0], name=best), ROOT / "models/cancel_model.joblib")

@safe("flight fares")
def _():
    C = {"Delhi": (28.61, 77.21), "Mumbai": (19.08, 72.88), "Bangalore": (12.97, 77.59), "Kolkata": (22.57, 88.36), "Hyderabad": (17.39, 78.49), "Chennai": (13.08, 80.27)}
    f = pd.read_csv(RAWD / "Clean_Dataset.csv"); f = f[f.source_city.isin(C) & f.destination_city.isin(C)].copy()
    la1, lo1 = [np.radians(f.source_city.map(lambda c: C[c][i])) for i in (0, 1)]; la2, lo2 = [np.radians(f.destination_city.map(lambda c: C[c][i])) for i in (0, 1)]
    f["km"] = 12742 * np.arcsin(np.sqrt(np.sin((la2 - la1) / 2) ** 2 + np.cos(la1) * np.cos(la2) * np.sin((lo2 - lo1) / 2) ** 2))
    f["stops_n"] = f.stops.map({"zero": 0, "one": 1, "two_or_more": 2}).fillna(1); f["biz"] = (f["class"] == "Business").astype(int)
    f = f.sample(n=min(80000, len(f)), random_state=42); X, y = f[["km", "stops_n", "biz", "days_left"]], f.price * INR_PKR
    a, b, ya, yb = train_test_split(X, y, test_size=0.2, random_state=42)
    ms = {"Linear Regression": LinearRegression(), "Random Forest": RandomForestRegressor(n_estimators=100, max_depth=14, n_jobs=-1, random_state=42), "Gradient Boosting": HistGradientBoostingRegressor(max_iter=250, random_state=42)}
    res, fit_ = [], {}
    for n, m in ms.items():
        m.fit(a, ya); p = m.predict(b); fit_[n] = (m, p); res.append(dict(model=n, r2=r2_score(yb, p), mae=mean_absolute_error(yb, p), rmse=mean_squared_error(yb, p) ** .5))
    best = max(res, key=lambda r: r["r2"])["model"]; ix = np.random.RandomState(2).choice(len(yb), 250, replace=False)
    out["flight"] = dict(models=res, best=best, max_km=float(f.km.max()), inr_pkr=INR_PKR, scatter=[dict(actual=round(float(yb.iloc[j])), pred=round(float(fit_[best][1][j]))) for j in ix])
    joblib.dump(dict(model=fit_[best][0], max_km=float(f.km.max())), ROOT / "models/flight_model.joblib")

@safe("seasonality")
def _():
    mc = pd.read_csv(RAWD / "global_tourism_travel_trends.csv")["month"]; c = mc.value_counts()
    c = c.reindex([m for m in MONTHS if m in c.index]) if set(c.index) & set(MONTHS) else c.sort_index()
    out["seasonality"] = [dict(month=str(k), trips=int(v)) for k, v in c.items()]

@safe("course lab (Iris)")
def _():
    from sklearn.datasets import load_iris; from sklearn.pipeline import make_pipeline; from sklearn.model_selection import cross_val_score
    from sklearn.neighbors import KNeighborsClassifier; from sklearn.naive_bayes import GaussianNB; from sklearn.svm import SVC; from sklearn.tree import DecisionTreeClassifier
    from sklearn.linear_model import Perceptron; from sklearn.ensemble import BaggingClassifier, AdaBoostClassifier; from sklearn.decomposition import PCA
    from sklearn.cluster import KMeans; from sklearn.mixture import GaussianMixture
    iris = load_iris(); Xi, yi = iris.data, iris.target; Xa, Xb, ya, yb = train_test_split(Xi, yi, test_size=.3, random_state=42, stratify=yi)
    ms = {"K-Nearest Neighbours": KNeighborsClassifier(5), "Naive Bayes": GaussianNB(), "SVM (linear)": SVC(kernel="linear"), "SVM (RBF)": SVC(), "Decision Tree (ID3, entropy)": DecisionTreeClassifier(criterion="entropy", random_state=42),
          "Logistic Regression": LogisticRegression(max_iter=300), "Perceptron": Perceptron(random_state=42), "Bagging": BaggingClassifier(random_state=42), "AdaBoost": AdaBoostClassifier(random_state=42), "Random Forest": RandomForestClassifier(random_state=42)}
    rows = []
    for n, m in ms.items():
        pipe = make_pipeline(StandardScaler(), m); cv = cross_val_score(pipe, Xi, yi, cv=5); pipe.fit(Xa, ya); p = pipe.predict(Xb)
        rows.append(dict(model=n, cv=float(cv.mean()), cv_std=float(cv.std()), test=accuracy_score(yb, p), f1=f1_score(yb, p, average="macro")))
    Z = StandardScaler().fit_transform(Xi); pca = PCA(2); P2 = pca.fit_transform(Z); km = KMeans(3, n_init=10, random_state=42).fit(Z); em = GaussianMixture(3, random_state=42).fit(Z); el = em.predict(Z)
    out["lab"] = dict(classifiers=rows, classes=list(iris.target_names), pca_var=[float(v) for v in pca.explained_variance_ratio_],
        silhouette=dict(kmeans=float(silhouette_score(Z, km.labels_)), em=float(silhouette_score(Z, el))),
        points=[dict(x=round(float(P2[i, 0]), 3), y=round(float(P2[i, 1]), 3), label=int(yi[i]), kmeans=int(km.labels_[i]), em=int(el[i])) for i in range(len(yi))])

@safe("price factors")
def _():
    """What the bookings data can teach honestly: HOW a price changes (room type, month, booking lead, stay length), not the price LEVEL.
    Portuguese euro prices are not Pakistani prices, so the level comes from your Pakistan hotel table in trip.py. Here we measure relative effects
    with the tuned boosting model by changing one input at a time on real test rows and averaging the predicted price (partial dependence)."""
    g, lg = best_g[3], best_g[2]; S = Xte.sample(n=min(3000, len(Xte)), random_state=3)
    def level(**over):
        Z = S.copy()
        for k, v in over.items():
            if k in Z.columns: Z[k] = v
        return float(np.mean(predict(g, pre.transform(Z[CAT + NUM]), None, lg)))
    share = df["reserved_room_type"].value_counts(normalize=True); letters = [l for l in share.index if share[l] >= .015]; ref = "A" if "A" in letters else letters[0]
    lv = {l: level(reserved_room_type=l) / level(reserved_room_type=ref) for l in letters}
    suite_l = max(lv, key=lv.get); mid = [l for l in lv if l not in (ref, suite_l)]
    target = lv[suite_l] ** .5; deluxe_l = min(mid, key=lambda l: abs(lv[l] - target)) if mid else suite_l
    rooms = {"standard": dict(letter=ref, factor=1.0), "deluxe": dict(letter=deluxe_l, factor=round(lv[deluxe_l], 3)), "suite": dict(letter=suite_l, factor=round(lv[suite_l], 3))}
    mon = [level(arrival_date_month=m, arrival_date_week_number=round(i * 52 / 12 + 2)) for i, m in enumerate(MONTHS)]; mm = float(np.mean(mon)); mon = [round(v / mm, 3) for v in mon]
    r30 = level(lead_time=30); lead = [[d, round(level(lead_time=d) / r30, 3)] for d in (0, 3, 7, 14, 30, 60, 90, 180, 300)]
    n3 = level(nights=3); nights = [[n, round(level(nights=n) / n3, 3)] for n in (1, 2, 3, 4, 5, 7, 10, 14)]
    hk = {h: round(level(hotel=h) / level(hotel="City Hotel"), 3) for h in df["hotel"].unique()} if "hotel" in df.columns else {}
    fac = dict(rooms=rooms, month=mon, lead=lead, nights=nights, hotel_kind=hk, all_rooms={k: round(v, 3) for k, v in sorted(lv.items(), key=lambda kv: kv[1])}, source="hotel_bookings.csv, boosting model, one input changed at a time")
    (ROOT / "models/price_factors.json").write_text(json.dumps(fac, indent=1))
    out["factors"] = fac
    ok = rooms["deluxe"]["factor"] > 1.0 and rooms["suite"]["factor"] >= rooms["deluxe"]["factor"]
    print("room factors", rooms, "| order sensible:", ok, "| months", mon, flush=True)

@safe("transport fares")
def _():
    """Re-fits the plane and train fare curves from every row in *transport*.csv (mode, from_city, to_city, price_pkr). With few rows the fit is
    pulled strongly toward the built-in curve, so 4 rows cannot make a wild curve; with hundreds of rows the data wins."""
    import sys; sys.path.insert(0, str(ROOT)); from backend import geo
    idx = {}
    for c in geo.cities():
        k = c["name"].lower()
        if k not in idx or c["pop"] > idx[k]["pop"]: idx[k] = c
    frames = [pd.read_csv(p) for p in sorted(RAWD.glob("*.csv")) if "transport" in p.name.lower()]
    if not frames: raise RuntimeError("no *transport*.csv in data/raw")
    t = pd.concat(frames, ignore_index=True); t = t.dropna(subset=["mode", "from_city", "to_city", "price_pkr"]); rows = []
    for r in t.itertuples():
        a, b = idx.get(str(r.from_city).lower()), idx.get(str(r.to_city).lower())
        if not (a and b): continue
        mode = str(r.mode).lower(); km = geo.hav(a, b)
        if mode == "train":
            rr = geo.rail_route(a, b); km = rr["km"] if rr else km * 1.15
        rows.append(dict(mode=mode, km=km, price=float(r.price_pkr), dom=a["country"] == b["country"]))
    R = pd.DataFrame(rows); FARE_DOM, FARE_INTL, TRAIN_KM = (8000, 18), (35000, 17, 12, 2000), 6; K = 6
    def shrink(fit, prior, n): w = n / (n + K); return w * fit + (1 - w) * prior
    fd, fi, tk = list(FARE_DOM), list(FARE_INTL), TRAIN_KM; used = {}
    for name, sel in (("dom", (R["mode"] == "plane") & R["dom"]), ("intl", (R["mode"] == "plane") & ~R["dom"])):
        s = R[sel] if len(R) else R
        if len(s) >= 3:
            b, a = np.polyfit(s["km"], s["price"], 1); b, a = max(b, 1.0), max(a, 0.0); tgt = fd if name == "dom" else fi
            tgt[0] = round(shrink(a, tgt[0], len(s))); tgt[1] = round(shrink(b, tgt[1], len(s)), 2)
        used[name] = len(s)
    s = R[R["mode"] == "train"] if len(R) else R
    if len(s) >= 3: tk = round(shrink(float((s["price"] / s["km"]).median()), tk, len(s)), 2)
    used["train"] = len(s)
    def pred(r):
        if r.mode == "plane":
            if r.dom: return fd[0] + fd[1] * r.km
            return fi[0] + fi[1] * min(r.km, fi[3]) + fi[2] * max(r.km - fi[3], 0)
        return tk * r.km if r.mode == "train" else np.nan
    chk = [dict(mode=r.mode, km=round(r.km), listed=r.price, fitted=round(pred(r))) for r in R.itertuples() if not np.isnan(pred(r))]
    mape = float(np.mean([abs(c["fitted"] - c["listed"]) / c["listed"] for c in chk])) if chk else None
    fit = dict(plane_dom=fd, plane_intl=fi, train_per_km=tk, car_per_km=30, rows_used=used, mape=mape, check=chk[:40])
    (ROOT / "models/transport_fit.json").write_text(json.dumps(fit, indent=1)); out["transport"] = fit
    print("transport fit", {k: v for k, v in fit.items() if k != "check"}, flush=True)

(ROOT / "models/metrics.json").write_text(json.dumps(out, default=float))
print("best price model:", best)
for r in out["regression"]: print(r)
for c in out["classification"]: print(c["model"], round(c["accuracy"], 3))

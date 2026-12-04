"""Compare GloFAS historical discharge with gauge observations at one point.

Obs CSV needs columns: date, discharge (m3/s). Writes a JSON report with bias, correlation, KGE,
observed-vs-model return period flows, and optionally the model-equivalent of a gauge action discharge.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from process import gumbel_thresholds


def kge(sim, obs):
    r = np.corrcoef(sim, obs)[0, 1]
    a = np.std(sim) / np.std(obs)
    b = np.mean(sim) / np.mean(obs)
    return float(1 - np.sqrt((r - 1) ** 2 + (a - 1) ** 2 + (b - 1) ** 2))


def model_equivalent(q_obs, obs, model):
    """Empirical quantile mapping: model discharge with the same non-exceedance probability as q_obs."""
    p = np.mean(np.sort(obs) <= q_obs)
    return float(np.quantile(model, min(max(p, 0.0), 1.0)))


def compare(hist, obs_df, rps, action_q=None):
    h = hist.assign(date=pd.to_datetime(hist["date"])).set_index("date")["q_model"]
    o = obs_df.assign(date=pd.to_datetime(obs_df["date"])).set_index("date")["discharge"]
    j = pd.concat([h, o], axis=1, join="inner").dropna()
    j.columns = ["model", "obs"]
    if len(j) < 365:
        raise ValueError(f"Only {len(j)} overlapping days; need at least one year")
    rep = {
        "n_days": int(len(j)), "period": [str(j.index.min().date()), str(j.index.max().date())],
        "bias_pct": float(100 * (j.model.mean() / j.obs.mean() - 1)),
        "pearson_r": float(np.corrcoef(j.model, j.obs)[0, 1]), "kge": kge(j.model.values, j.obs.values),
    }
    am_o = j.obs.groupby(j.index.year).max()
    am_m = j.model.groupby(j.index.year).max()
    if len(am_o) >= 10:
        to, tm = gumbel_thresholds(am_o.values, rps), gumbel_thresholds(am_m.values, rps)
        rep["return_period_flows"] = {str(rp): {"obs": to[rp], "model": tm[rp], "ratio_model_to_obs": tm[rp] / to[rp]} for rp in rps}
    else:
        rep["return_period_flows"] = f"only {len(am_o)} overlapping years; need 10 for Gumbel fit"
    if action_q is not None:
        rep["action_q_obs"] = action_q
        rep["action_q_model_equivalent"] = model_equivalent(action_q, j.obs.values, j.model.values)
    return rep


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--hist", required=True, help="data/hist_<id>.csv written by run_daily")
    ap.add_argument("--obs", required=True)
    ap.add_argument("--action-q", type=float, default=None, help="gauge discharge (m3/s) that triggers action")
    ap.add_argument("--rps", type=int, nargs="+", default=[2, 5, 20])
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    rep = compare(pd.read_csv(a.hist), pd.read_csv(a.obs), a.rps, a.action_q)
    txt = json.dumps(rep, indent=1)
    print(txt)
    if a.out:
        Path(a.out).write_text(txt)

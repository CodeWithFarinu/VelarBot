"""Multi-Model Machine Learning Meta-Labeling Ensemble & Per-Pair Intelligence Gate.

Integrates 4 diverse machine learning architectures trained on multi-year broker
OHLCV history (2020-2026) with Marcos Lopez de Prado Triple-Barrier Meta-Labeling:
1. HistGradientBoostingClassifier (Gradient Boosted Histogram Decision Trees)
2. RandomForestClassifier         (Bagged Ensemble of 200 Decision Trees)
3. ExtraTreesClassifier           (200 Extremely Randomized Trees)
4. MLPClassifier + StandardScaler (Deep Multi-Layer Perceptron Neural Network)
+ LogisticRegression Calibrated Meta-Stacker & Per-Pair Bayesian Profile.

Uses a 100% version-independent Pure-NumPy inference engine (``ml_prop_models_portable.npz``
+ ``ml_prop_models_meta.json``) so model inference runs in < 0.4ms across any Python /
scikit-learn version without pickle Cython ABI mismatches.
"""

from __future__ import annotations

import json
import logging
import pickle
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from velarbot.strategies.indicators import (
    adx,
    atr,
    bollinger_bands,
    efficiency_ratio,
    ema,
    rsi,
    vwap_bands,
)

log = logging.getLogger(__name__)

_STRAT_CODE = {
    "TrendFollowing": 1.0,
    "PonsiNisonSniperV2": 1.0,
    "Swing": 1.0,
    "MultiAgentQuant": 1.0,
    "DayTraderSkills": 2.0,
    "Breakout": 2.0,
    "SqueezeMomentum": 2.0,
    "QuantRegimeRouter": 2.0,
    "SMC": 3.0,
    "VWAPReversion": 4.0,
}

_ASSET_CLASS = {
    "XAUUSD": 1.0,
    "USOIL": 1.5,
    "BTCUSD": 2.0,
    "ETHUSD": 2.0,
    "US30": 3.0,
    "USDJPY": 4.0,
    "EURJPY": 4.0,
    "GBPJPY": 4.0,
}


def _sigmoid(x: float | np.ndarray) -> float | np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.clip(x, -40.0, 40.0)))


def _eval_forest_numpy(
    x1d: np.ndarray,
    left: np.ndarray,
    right: np.ndarray,
    feat: np.ndarray,
    thresh: np.ndarray,
    prob1: np.ndarray,
) -> float:
    """Vectorized evaluation of 200 RandomForest / ExtraTrees decision trees in pure NumPy."""
    n_trees = left.shape[0]
    t_idx = np.arange(n_trees, dtype=np.int32)
    nodes = np.zeros(n_trees, dtype=np.int32)
    for _ in range(32):
        f_idx = feat[t_idx, nodes]
        active = f_idx >= 0
        if not np.any(active):
            break
        act_t = t_idx[active]
        act_n = nodes[active]
        go_left = x1d[f_idx[active]] <= thresh[act_t, act_n]
        nodes[active] = np.where(go_left, left[act_t, act_n], right[act_t, act_n])
    return float(np.mean(prob1[t_idx, nodes]))


def _eval_hgb_numpy(
    x1d: np.ndarray,
    baseline: float,
    left: np.ndarray,
    right: np.ndarray,
    feat: np.ndarray,
    thresh: np.ndarray,
    val: np.ndarray,
    is_leaf: np.ndarray,
    miss_left: np.ndarray,
) -> float:
    """Vectorized evaluation of 200 HistGradientBoosting trees in pure NumPy."""
    n_trees = left.shape[0]
    t_idx = np.arange(n_trees, dtype=np.int32)
    nodes = np.zeros(n_trees, dtype=np.int32)
    for _ in range(32):
        active = is_leaf[t_idx, nodes] == 0
        if not np.any(active):
            break
        act_t = t_idx[active]
        act_n = nodes[active]
        xv = x1d[feat[act_t, act_n]]
        nan_m = np.isnan(xv)
        go_left = np.where(
            nan_m, miss_left[act_t, act_n] == 1, xv <= thresh[act_t, act_n]
        )
        nodes[active] = np.where(go_left, left[act_t, act_n], right[act_t, act_n])
    raw = baseline + float(np.sum(val[t_idx, nodes]))
    return float(_sigmoid(raw))


def _eval_mlp_numpy(
    x1d: np.ndarray,
    mean: np.ndarray,
    scale: np.ndarray,
    weights: List[Tuple[np.ndarray, np.ndarray]],
) -> float:
    """3-layer Deep MLP forward pass (StandardScaler + ReLU hidden layers + Sigmoid output)."""
    h = (x1d.astype(np.float64) - mean) / np.where(scale == 0.0, 1.0, scale)
    for idx, (w, b) in enumerate(weights):
        h = h @ w + b
        if idx < len(weights) - 1:
            h = np.maximum(0.0, h)
    return float(_sigmoid(float(np.ravel(h)[0])))


class PropMLEnsembleEngine:
    """Real-time Multi-Model ML Meta-Labeling Predictor & Pair-Specific Gatekeeper."""

    def __init__(
        self,
        model_path: Path | str = "var/ml_prop_models.pkl",
        broker_utc_offset_hours: float = 2.0,
    ):
        self.model_path = Path(model_path)
        self.portable_npz_path = self.model_path.with_name(
            "ml_prop_models_portable.npz"
        )
        self.portable_meta_path = self.model_path.with_name("ml_prop_models_meta.json")
        self.broker_utc_offset_hours = float(broker_utc_offset_hours)
        self._lock = threading.RLock()
        self._portable: Optional[Dict[str, Any]] = None
        self._meta: Optional[Dict[str, Any]] = None
        self._meta_mtime: float = 0.0
        self._bundle: Optional[Dict[str, Any]] = None
        self._load()

    def _load(self) -> None:
        with self._lock:
            # 1. Prefer version-independent Pure-NumPy portable bundle (zero sklearn version issues!)
            if self.portable_npz_path.exists() and self.portable_meta_path.exists():
                try:
                    z = np.load(self.portable_npz_path)
                    weights_dict = {k: z[k] for k in z.files}
                    meta_info = json.loads(
                        self.portable_meta_path.read_text(encoding="utf-8")
                    )
                    n_layers = int(weights_dict["mlp_n_layers"][0])
                    mlp_layers = [
                        (weights_dict[f"mlp_w{i}"], weights_dict[f"mlp_b{i}"])
                        for i in range(n_layers)
                    ]
                    weights_dict["mlp_layers"] = mlp_layers
                    self._portable = weights_dict
                    self._meta = meta_info
                    self._meta_mtime = self.portable_meta_path.stat().st_mtime
                    log.info(
                        "Loaded Portable PropMLEnsemble v%s (4 pure-NumPy models, OOS AUC=%.4f)",
                        meta_info.get("version", "3.1.0"),
                        float(meta_info.get("ensemble_oos_auc", 0.0)),
                    )
                    return
                except Exception as exc:
                    log.warning(
                        "Portable ML bundle load warning (%s): %s",
                        self.portable_npz_path,
                        exc,
                    )

            # 2. Fallback to pickle bundle if same sklearn version
            if not self.model_path.exists():
                return
            try:
                with self.model_path.open("rb") as fp:
                    data = pickle.load(fp)
                if isinstance(data, dict) and "models" in data:
                    self._bundle = data
                    self._meta = data
                    log.info(
                        "Loaded Pickle PropMLEnsemble v%s (%d models, OOS AUC=%.4f)",
                        data.get("version", "?"),
                        len(data.get("models", {})),
                        float(data.get("ensemble_oos_auc", 0.0)),
                    )
            except Exception as exc:
                log.warning(
                    "Could not load ML ensemble bundle (%s): %s", self.model_path, exc
                )
                self._bundle = None

    @property
    def is_ready(self) -> bool:
        return (self._portable is not None and self._meta is not None) or (
            self._bundle is not None and bool(self._bundle.get("models"))
        )

    def get_pair_profile(self, symbol: str) -> Dict[str, Any]:
        clean = symbol.split(".")[0].rstrip("m").rstrip("_").upper()
        if not self._meta:
            return {
                "approved": True,
                "risk_multiplier": 1.0,
                "scoop_lock_trigger_r": 0.78,
            }
        return dict(
            self._meta.get("pair_profiles", {}).get(
                clean,
                {
                    "approved": True,
                    "risk_multiplier": 1.0,
                    "scoop_lock_trigger_r": 0.78,
                },
            )
        )

    def extract_features(
        self,
        symbol: str,
        strategy: str,
        direction: int,
        df_h1: pd.DataFrame,
        df_m15: pd.DataFrame,
        df_m5: pd.DataFrame,
        spread_r: float = 0.05,
        tf_code: float = 1.0,
    ) -> Optional[np.ndarray]:
        if df_m5 is None or len(df_m5) < 35:
            return None

        clean = symbol.split(".")[0].rstrip("m").rstrip("_").upper()
        d = float(direction)

        c_s = df_m5["close"]
        c = c_s.to_numpy(float)
        o = df_m5["open"].to_numpy(float)
        h = df_m5["high"].to_numpy(float)
        lo = df_m5["low"].to_numpy(float)
        v = (
            df_m5["volume"].to_numpy(float)
            if "volume" in df_m5.columns
            else np.ones(len(df_m5))
        )

        e9 = ema(c_s, 9).to_numpy(float)
        e20 = ema(c_s, 20).to_numpy(float)
        e50 = ema(c_s, 50).to_numpy(float)
        e200 = ema(c_s, 200 if len(c_s) >= 200 else 50).to_numpy(float)
        atr_s = atr(df_m5, 14)
        atr_arr = atr_s.to_numpy(float)
        atr50 = float(atr_s.rolling(50, min_periods=5).mean().iloc[-1])
        cur_atr = max(float(atr_arr[-1]), 1e-9)
        atr50 = max(atr50, 1e-9)

        rsi_arr = rsi(c_s, 14).to_numpy(float)
        adx_val = float(adx(df_m5, 14)["adx"].iloc[-1]) / 100.0
        ker_val = float(efficiency_ratio(c_s, 14).iloc[-1])

        bb_up, bb_mid_s, bb_lo = bollinger_bands(c_s, 20, 2.0)
        bb_mid = float(bb_mid_s.iloc[-1])
        bb_std = max(float((bb_up.iloc[-1] - bb_mid) / 2.0), 1e-9)
        _, vwap_s, _ = vwap_bands(df_m5, 2.0)
        vwap_now = float(vwap_s.iloc[-1])

        c0, o0, h0, l0 = float(c[-1]), float(o[-1]), float(h[-1]), float(lo[-1])
        span = max(h0 - l0, 1e-9)

        ext_e20 = ((c0 - float(e20[-1])) / cur_atr) * d
        e20_e50 = ((float(e20[-1]) - float(e50[-1])) / cur_atr) * d
        e50_e200 = ((float(e50[-1]) - float(e200[-1])) / cur_atr) * d
        e9_slope = ((float(e9[-1]) - float(e9[-4])) / cur_atr) * d

        rsi_norm = ((float(rsi_arr[-1]) - 50.0) / 50.0) * d
        rsi_delta = ((float(rsi_arr[-1]) - float(rsi_arr[-3])) / 25.0) * d
        roc5 = ((c0 - float(c[-6])) / cur_atr) * d
        roc14 = ((c0 - float(c[-15])) / cur_atr) * d

        hi20 = float(np.max(h[-21:-1]))
        lo20 = float(np.min(lo[-21:-1]))
        raw_pos20 = (c0 - lo20) / max(hi20 - lo20, 1e-9)
        chase_pos20 = raw_pos20 if direction == 1 else (1.0 - raw_pos20)

        z_bb = ((c0 - bb_mid) / bb_std) * d
        vwap_dist = ((c0 - vwap_now) / cur_atr) * d

        seg = c[-21:]
        d1 = float(np.var(np.diff(seg)))
        d4 = float(np.var(seg[4:] - seg[:-4]) / 4.0)
        var_ratio = float(np.clip(d4 / max(d1, 1e-12), 0.2, 2.5))

        atr_ratio = min(3.0, cur_atr / atr50)
        vol20_mean = max(float(np.mean(v[-21:-1])), 1.0)
        vol_ratio = min(4.0, float(v[-1]) / vol20_mean)
        body_ratio = ((c0 - o0) / span) * d
        fav_wick = (
            ((min(o0, c0) - l0) / span)
            if direction == 1
            else ((h0 - max(o0, c0)) / span)
        )
        adv_wick = (
            ((h0 - max(o0, c0)) / span)
            if direction == 1
            else ((min(o0, c0) - l0) / span)
        )

        htf_bias = 0.0
        if df_h1 is not None and len(df_h1) >= 25:
            hf = float(ema(df_h1["close"], 20).iloc[-1])
            hs = float(ema(df_h1["close"], 50 if len(df_h1) >= 50 else 25).iloc[-1])
            ha = max(float(atr(df_h1, 14).iloc[-1]), 1e-9)
            if abs(hf - hs) >= 0.25 * ha:
                htf_bias = 1.0 if hf > hs else -1.0
        htf_aligned = htf_bias * d

        struct_aligned = 0.0
        if df_m15 is not None and len(df_m15) >= 25:
            mc0 = float(df_m15["close"].iloc[-1])
            me20 = float(ema(df_m15["close"], 20).iloc[-1])
            me50 = float(ema(df_m15["close"], 50 if len(df_m15) >= 50 else 25).iloc[-1])
            if direction == 1:
                struct_aligned = 1.0 if (mc0 > me50 and me20 >= me50) else -1.0
            else:
                struct_aligned = 1.0 if (mc0 < me50 and me20 <= me50) else -1.0

        last_ts = df_m5.index[-1]
        utc_hr = ((float(last_ts.hour) - self.broker_utc_offset_hours) % 24.0) + float(
            last_ts.minute
        ) / 60.0
        hr_sin = float(np.sin(2.0 * np.pi * utc_hr / 24.0))
        hr_cos = float(np.cos(2.0 * np.pi * utc_hr / 24.0))
        is_prime_09_13 = 1.0 if 9.0 <= utc_hr < 14.0 else 0.0

        row: List[float] = [
            ext_e20,
            e20_e50,
            e50_e200,
            e9_slope,
            adx_val,
            ker_val,
            rsi_norm,
            rsi_delta,
            roc5,
            roc14,
            chase_pos20,
            z_bb,
            vwap_dist,
            var_ratio,
            atr_ratio,
            vol_ratio,
            body_ratio,
            fav_wick,
            adv_wick,
            htf_aligned,
            struct_aligned,
            hr_sin,
            hr_cos,
            is_prime_09_13,
            float(spread_r),
            float(tf_code),
            _ASSET_CLASS.get(clean, 0.0),
            _STRAT_CODE.get(strategy, 1.0),
        ]
        return np.asarray([row], dtype=np.float32)

    def _predict_portable(self, x1d: np.ndarray) -> Tuple[Dict[str, float], float]:
        w = self._portable
        p_hgb = _eval_hgb_numpy(
            x1d,
            float(w["hgb_baseline"][0]),
            w["hgb_left"],
            w["hgb_right"],
            w["hgb_feat"],
            w["hgb_thresh"],
            w["hgb_val"],
            w["hgb_is_leaf"],
            w["hgb_miss_left"],
        )
        p_rf = _eval_forest_numpy(
            x1d,
            w["rf_left"],
            w["rf_right"],
            w["rf_feat"],
            w["rf_thresh"],
            w["rf_prob1"],
        )
        p_et = _eval_forest_numpy(
            x1d,
            w["et_left"],
            w["et_right"],
            w["et_feat"],
            w["et_thresh"],
            w["et_prob1"],
        )
        p_mlp = _eval_mlp_numpy(
            x1d,
            w["mlp_mean"],
            w["mlp_scale"],
            w["mlp_layers"],
        )
        indiv = {
            "HistGradientBoosting": round(p_hgb, 4),
            "RandomForest": round(p_rf, 4),
            "ExtraTrees": round(p_et, 4),
            "DeepMLP_NeuralNet": round(p_mlp, 4),
        }
        p_vec = np.array([p_hgb, p_rf, p_et, p_mlp], dtype=np.float64)
        logit = float(
            p_vec @ w["meta_coef"].ravel() + float(w["meta_intercept"].ravel()[0])
        )
        meta_p = float(_sigmoid(logit))
        ens_p = 0.50 * meta_p + 0.50 * float(np.mean(p_vec))
        return indiv, ens_p

    def evaluate_signal(
        self,
        symbol: str,
        strategy: str,
        direction: int,
        df_h1: pd.DataFrame,
        df_m15: pd.DataFrame,
        df_m5: pd.DataFrame,
        spread_r: float = 0.05,
    ) -> Tuple[bool, Dict[str, Any]]:
        """Run all 4 ML models + Meta-Calibrator + Per-Pair Empirical Gate on candidate signal."""
        clean = symbol.split(".")[0].rstrip("m").rstrip("_").upper()
        if self.portable_meta_path.exists():
            try:
                cur_mt = self.portable_meta_path.stat().st_mtime
                if not self.is_ready or cur_mt > self._meta_mtime:
                    self._load()
            except OSError:
                pass
        if not self.is_ready:
            return True, {
                "ml_prob": 0.55,
                "conviction_scale": 1.0,
                "reason": "ML bundle not loaded (passthrough)",
            }

        profile = self.get_pair_profile(clean)
        live_net = float(profile.get("live_net_pnl", 0.0) or 0.0)
        if not profile.get("approved", True) and live_net <= -15.0:
            return False, {
                "ml_prob": 0.0,
                "conviction_scale": 0.0,
                "reason": f"Pair Quarantine ({clean}): negative multi-year OOS & live expectancy (${live_net:+.2f})",
            }

        X = self.extract_features(
            clean, strategy, direction, df_h1, df_m15, df_m5, spread_r=spread_r
        )
        if X is None:
            return True, {
                "ml_prob": 0.52,
                "conviction_scale": 1.0,
                "reason": "Insufficient bars for ML vector",
            }

        with self._lock:
            quantiles = self._meta.get(
                "quantiles", {"q60": 0.463, "q72": 0.471, "q82": 0.478}
            )
            if self._portable is not None:
                indiv_probs, ens_p = self._predict_portable(X[0])
            else:
                models: Dict[str, Any] = self._bundle["models"]
                meta = self._bundle.get("meta_calibrator")
                indiv_probs = {}
                p_vec = []
                for m_name, mdl in models.items():
                    p_val = float(mdl.predict_proba(X)[0, 1])
                    indiv_probs[m_name] = round(p_val, 4)
                    p_vec.append(p_val)
                z_arr = np.asarray([p_vec], dtype=np.float64)
                mean_p = float(np.mean(p_vec))
                ens_p = (
                    (0.50 * float(meta.predict_proba(z_arr)[0, 1]) + 0.50 * mean_p)
                    if meta is not None
                    else mean_p
                )

        min_req = float(profile.get("min_ml_prob", quantiles.get("q60", 0.463)))
        if not profile.get("approved", True):
            min_req = max(min_req, float(quantiles.get("q82", 0.478)))

        approved = ens_p >= min_req
        q82 = float(quantiles.get("q82", 0.478))
        q72 = float(quantiles.get("q72", 0.471))
        conv_scale = 1.25 if ens_p >= q82 else (1.05 if ens_p >= q72 else 0.90)
        conv_scale *= float(profile.get("risk_multiplier", 1.0))

        return approved, {
            "ml_prob": round(ens_p, 4),
            "min_required": round(min_req, 4),
            "models": indiv_probs,
            "conviction_scale": round(float(np.clip(conv_scale, 0.50, 1.35)), 2),
            "reason": (
                f"4-Model ML Approved (P={ens_p:.3f} >= {min_req:.3f}, scale={conv_scale:.2f}x)"
                if approved
                else f"4-Model ML Veto (P={ens_p:.3f} < {min_req:.3f})"
            ),
        }

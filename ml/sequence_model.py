"""Phase 9: Level 3 lightweight sequence model, autoencoder similarity & INT8 quantization."""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any, Sequence

# Support running directly via `python ml/sequence_model.py` from repo root.
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ml.adraw_reader import (
    FLAG_LMB_DOWN,
    FLAG_SHOT_EVENT,
    AdRawSession,
    load_sessions_dir,
)
from ml.features import MIN_VALID_DT_NS, _wrap_delta_deg

try:
    import numpy as np

    HAS_NUMPY = True
except ImportError:  # pragma: no cover - optional fallback
    np = None  # type: ignore[assignment]
    HAS_NUMPY = False

try:
    from sklearn.linear_model import LogisticRegression

    HAS_SKLEARN = True
except ImportError:  # pragma: no cover - optional fallback
    LogisticRegression = None  # type: ignore[assignment]
    HAS_SKLEARN = False

FEATURE_NAMES: tuple[str, ...] = (
    "dx",
    "dy",
    "dt_ms",
    "err_yaw",
    "err_pitch",
    "tgt_vel_y",
    "tgt_vel_p",
    "btn",
)
LABEL_NAMES: tuple[str, ...] = ("clean", "overshoot", "panic_click", "high_jitter")
SEED = 42


def _label_window(
    steps: Sequence[list[float]],
    shot_flags: Sequence[int],
) -> str:
    """Assign a physical defect label to a single `[W, 8]` telemetry window."""
    if not steps:
        return "clean"

    errs = [math.hypot(s[3], s[4]) for s in steps]
    dx_vals = [s[0] for s in steps]
    dy_vals = [s[1] for s in steps]
    btn_shots = sum(1 for f in shot_flags if f & FLAG_SHOT_EVENT)

    # Sign flips in horizontal/vertical velocity indicate jitter / tremor.
    sign_flips = 0
    for i in range(1, len(dx_vals)):
        if dx_vals[i] * dx_vals[i - 1] < -4.0:
            sign_flips += 1
        if dy_vals[i] * dy_vals[i - 1] < -4.0:
            sign_flips += 1

    # Zero-crossing of signed yaw error after high initial error indicates overshoot.
    crossed = False
    for i in range(1, len(steps)):
        if abs(steps[i - 1][3]) > 0.6 and steps[i][3] * steps[i - 1][3] < 0.0:
            crossed = True
            break

    max_err = max(errs)
    if btn_shots >= 2 and max_err > 1.8:
        return "panic_click"
    if crossed and max_err > 1.2:
        return "overshoot"
    if sign_flips >= max(8, len(steps) // 4):
        return "high_jitter"
    return "clean"


def extract_sequence_windows(
    session: AdRawSession,
    window_len: int = 64,
    stride: int = 16,
) -> tuple[Any, list[str]]:
    """Build `[N, window_len, 8]` feature windows guarding `dt < 50_000 ns`."""
    if window_len < 2 or stride < 1:
        raise ValueError("window_len must be >= 2 and stride >= 1")

    samples = session.samples
    if len(samples) < 2:
        empty = np.zeros((0, window_len, 8), dtype=np.float32) if HAS_NUMPY else []
        return empty, []

    rows: list[list[float]] = []
    shot_flags: list[int] = []
    prev = samples[0]
    for curr in samples[1:]:
        dt_ns = curr.t_ns - prev.t_ns
        if dt_ns < MIN_VALID_DT_NS:
            continue
        dt_s = dt_ns * 1e-9
        dt_ms = dt_ns * 1e-6
        err_yaw = _wrap_delta_deg(curr.cam_yaw - curr.tgt_yaw)
        err_pitch = curr.cam_pitch - curr.tgt_pitch
        tgt_vel_y = _wrap_delta_deg(curr.tgt_yaw - prev.tgt_yaw) / dt_s
        tgt_vel_p = (curr.tgt_pitch - prev.tgt_pitch) / dt_s
        btn = 1.0 if (curr.flags & FLAG_LMB_DOWN) else 0.0
        rows.append(
            [
                float(curr.dx),
                float(curr.dy),
                float(dt_ms),
                float(err_yaw),
                float(err_pitch),
                float(tgt_vel_y),
                float(tgt_vel_p),
                btn,
            ]
        )
        shot_flags.append(curr.flags)
        prev = curr

    windows: list[list[list[float]]] = []
    labels: list[str] = []
    for start in range(0, len(rows) - window_len + 1, stride):
        chunk = rows[start : start + window_len]
        f_chunk = shot_flags[start : start + window_len]
        windows.append(chunk)
        labels.append(_label_window(chunk, f_chunk))

    if HAS_NUMPY:
        if not windows:
            return np.zeros((0, window_len, 8), dtype=np.float32), []
        return np.asarray(windows, dtype=np.float32), labels
    return windows, labels


def _conv1d_filterbank(windows: Any, kernels: Any) -> Any:
    """Apply fixed 1D temporal filter bank over `[N, W, C]` -> summary embedding `[N, D]`."""
    n_win, win_len, n_ch = windows.shape
    k_count, k_width = kernels.shape
    out_len = max(1, win_len - k_width + 1)

    feats: list[Any] = []
    # Channel-wise summary stats: mean, std, max-abs.
    feats.append(windows.mean(axis=1))
    feats.append(windows.std(axis=1))
    feats.append(np.abs(windows).max(axis=1))

    # 1D convolution bank using stride-sliced matrix sum (fast, pure numpy).
    for k_idx in range(k_count):
        kernel = kernels[k_idx]
        conv = np.zeros((n_win, out_len, n_ch), dtype=np.float32)
        for j in range(k_width):
            conv += kernel[j] * windows[:, j : j + out_len, :]
        feats.append(conv.mean(axis=1))
        feats.append(np.abs(conv).max(axis=1))
    return np.concatenate(feats, axis=1).astype(np.float32)


def _default_kernels() -> Any:
    """Deterministic 6-filter temporal bank (mean, vel, accel, jitter, rise, fall)."""
    return np.asarray(
        [
            [0.2, 0.2, 0.2, 0.2, 0.2],
            [-0.5, -0.25, 0.0, 0.25, 0.5],
            [0.25, -0.5, 0.5, -0.5, 0.25],
            [-1.0, 1.0, -1.0, 1.0, -1.0],
            [-0.5, -0.5, 0.0, 0.5, 0.5],
            [0.5, 0.5, 0.0, -0.5, -0.5],
        ],
        dtype=np.float32,
    )


def quantize_int8_per_tensor(weights: Any) -> dict[str, Any]:
    """Symmetric per-tensor INT8 quantization reporting exact MAE & compression ratio."""
    if HAS_NUMPY:
        arr = np.asarray(weights, dtype=np.float32)
        flat = arr.ravel()
        if flat.size == 0:
            return {
                "shape": list(arr.shape),
                "scale": 1.0,
                "mae": 0.0,
                "max_abs_err": 0.0,
                "fp32_bytes": 0,
                "int8_bytes": 0,
                "compression_ratio": 1.0,
                "q_int8": [],
            }
        max_abs = float(np.max(np.abs(flat)))
        scale = (max_abs / 127.0) if max_abs > 1e-12 else 1.0
        q = np.clip(np.rint(arr / scale), -127, 127).astype(np.int8)
        deq = q.astype(np.float32) * scale
        diff = np.abs(arr - deq)
        fp32_bytes = int(arr.size * 4)
        int8_bytes = int(arr.size * 1 + 4)  # int8 payload + float32 scale
        ratio = round(fp32_bytes / float(int8_bytes), 3) if int8_bytes > 0 else 1.0
        return {
            "shape": list(arr.shape),
            "scale": round(scale, 8),
            "mae": round(float(diff.mean()), 8),
            "max_abs_err": round(float(diff.max()), 8),
            "fp32_bytes": fp32_bytes,
            "int8_bytes": int8_bytes,
            "compression_ratio": ratio,
            "q_int8": q.ravel().tolist(),
        }

    # Pure-stdlib fallback.
    flat_py: list[float] = []
    for row in weights:
        if isinstance(row, (list, tuple)):
            flat_py.extend(float(x) for x in row)
        else:
            flat_py.append(float(row))
    if not flat_py:
        return {
            "shape": [0],
            "scale": 1.0,
            "mae": 0.0,
            "max_abs_err": 0.0,
            "fp32_bytes": 0,
            "int8_bytes": 0,
            "compression_ratio": 1.0,
            "q_int8": [],
        }
    max_abs = max(abs(x) for x in flat_py)
    scale = (max_abs / 127.0) if max_abs > 1e-12 else 1.0
    q_py = [max(-127, min(127, int(round(x / scale)))) for x in flat_py]
    diffs = [abs(x - qv * scale) for x, qv in zip(flat_py, q_py)]
    fp32_bytes = len(flat_py) * 4
    int8_bytes = len(flat_py) + 4
    return {
        "shape": [len(flat_py)],
        "scale": round(scale, 8),
        "mae": round(sum(diffs) / len(diffs), 8),
        "max_abs_err": round(max(diffs), 8),
        "fp32_bytes": fp32_bytes,
        "int8_bytes": int8_bytes,
        "compression_ratio": round(fp32_bytes / float(int8_bytes), 3),
        "q_int8": q_py,
    }


def _autoencoder_similarity(
    session_names: Sequence[str],
    session_embeddings: Any,
    bottleneck_dim: int = 8,
) -> tuple[dict[str, list[dict[str, Any]]], Any]:
    """Linear PCA bottleneck autoencoder returning per-session cosine similarity neighbors."""
    n_sess, d_feat = session_embeddings.shape
    mean_vec = session_embeddings.mean(axis=0, keepdims=True)
    centered = session_embeddings - mean_vec
    k = max(1, min(bottleneck_dim, n_sess, d_feat))
    _u, _s, vt = np.linalg.svd(centered, full_matrices=False)
    proj = vt[:k].T.astype(np.float32)  # [d_feat, k]
    latent = centered @ proj  # [n_sess, k]

    norms = np.linalg.norm(latent, axis=1, keepdims=True)
    norms = np.where(norms > 1e-9, norms, 1.0)
    unit = latent / norms
    sim_mat = unit @ unit.T

    neighbors: dict[str, list[dict[str, Any]]] = {}
    for i, name in enumerate(session_names):
        ranked = sorted(
            ((j, float(sim_mat[i, j])) for j in range(n_sess) if j != i),
            key=lambda pair: pair[1],
            reverse=True,
        )[:2]
        neighbors[name] = [
            {"session": session_names[j], "cosine_similarity": round(score, 4)}
            for j, score in ranked
        ]
    return neighbors, proj


def _train_numpy_fallback(x_std: Any, y: Any, num_classes: int) -> tuple[Any, Any, float]:
    """Deterministic ridge one-vs-all linear classifier when sklearn is absent."""
    n_samples, n_feat = x_std.shape
    y_oh = np.zeros((n_samples, num_classes), dtype=np.float32)
    y_oh[np.arange(n_samples), y] = 1.0
    reg = 1.0 * np.eye(n_feat, dtype=np.float32)
    weights = np.linalg.solve(x_std.T @ x_std + reg, x_std.T @ y_oh).T  # [C, D]
    bias = y_oh.mean(axis=0).astype(np.float32)
    preds = (x_std @ weights.T + bias).argmax(axis=1)
    acc = float((preds == y).mean())
    return weights.astype(np.float32), bias, acc


def _save_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def train_sequence_pipeline(
    sessions_dir: str | Path,
    out_json: str | Path = "data/models/seq_v1.json",
    *,
    window_len: int = 64,
    stride: int = 16,
    max_windows_per_session: int = 256,
) -> dict[str, Any]:
    """Train Level 3 conv-filterbank + classifier + autoencoder similarity + INT8 model."""
    out_path = Path(out_json)
    paired = load_sessions_dir(sessions_dir, require_adraw=False)
    valid_sessions = [sess for _row, sess in paired if sess is not None and len(sess.samples) > window_len]

    if not HAS_NUMPY:
        report: dict[str, Any] = {
            "status": "numpy_unavailable",
            "sessions_used": len(valid_sessions),
            "windows_total": 0,
            "onnx_exported": False,
            "onnx_note": "numpy is required for sequence model training.",
        }
        _save_json(out_path, report)
        return report

    if len(valid_sessions) < 2:
        report = {
            "status": "insufficient_data",
            "sessions_used": len(valid_sessions),
            "windows_total": 0,
            "onnx_exported": False,
            "onnx_note": "Need at least 2 valid .adraw sessions to train sequence model.",
        }
        _save_json(out_path, report)
        return report

    rng = np.random.default_rng(SEED)
    kernels = _default_kernels()
    all_embs: list[Any] = []
    all_labels: list[int] = []
    label_counts: dict[str, int] = {name: 0 for name in LABEL_NAMES}
    session_names: list[str] = []
    session_embs: list[Any] = []

    for sess in valid_sessions:
        wins, labels = extract_sequence_windows(sess, window_len=window_len, stride=stride)
        if wins.shape[0] == 0:
            continue
        if wins.shape[0] > max_windows_per_session:
            idx = np.linspace(0, wins.shape[0] - 1, max_windows_per_session, dtype=int)
            wins = wins[idx]
            labels = [labels[i] for i in idx]
        emb = _conv1d_filterbank(wins, kernels)
        all_embs.append(emb)
        session_names.append(sess.path.name)
        session_embs.append(emb.mean(axis=0))
        for lbl in labels:
            label_counts[lbl] = label_counts.get(lbl, 0) + 1
            all_labels.append(LABEL_NAMES.index(lbl))

    if len(session_names) < 2 or not all_embs:
        report = {
            "status": "insufficient_data",
            "sessions_used": len(session_names),
            "windows_total": 0,
            "onnx_exported": False,
            "onnx_note": "Not enough telemetry windows extracted.",
        }
        _save_json(out_path, report)
        return report

    x_all = np.concatenate(all_embs, axis=0)
    y_all = np.asarray(all_labels, dtype=np.int64)
    mu = x_all.mean(axis=0, keepdims=True)
    sigma = x_all.std(axis=0, keepdims=True)
    sigma = np.where(sigma > 1e-6, sigma, 1.0)
    x_std = ((x_all - mu) / sigma).astype(np.float32)

    unique_classes = np.unique(y_all)
    backend = "single_class_prior"
    val_acc = 1.0
    train_acc = 1.0
    if unique_classes.size < 2:
        coef = np.zeros((len(LABEL_NAMES), x_std.shape[1]), dtype=np.float32)
        intercept = np.zeros(len(LABEL_NAMES), dtype=np.float32)
        intercept[int(unique_classes[0])] = 1.0
    else:
        perm = rng.permutation(x_std.shape[0])
        split = max(1, int(0.8 * x_std.shape[0]))
        tr_idx = perm[:split]
        va_idx = perm[split:] if split < x_std.shape[0] else perm[:split]
        if HAS_SKLEARN and np.unique(y_all[tr_idx]).size >= 2:
            backend = "sklearn_logreg"
            clf = LogisticRegression(max_iter=300, random_state=SEED, C=1.0)
            clf.fit(x_std[tr_idx], y_all[tr_idx])
            train_acc = float(clf.score(x_std[tr_idx], y_all[tr_idx]))
            val_acc = float(clf.score(x_std[va_idx], y_all[va_idx]))
            coef = np.zeros((len(LABEL_NAMES), x_std.shape[1]), dtype=np.float32)
            intercept = np.zeros(len(LABEL_NAMES), dtype=np.float32)
            if clf.coef_.shape[0] == 1 and len(clf.classes_) == 2:
                c0, c1 = int(clf.classes_[0]), int(clf.classes_[1])
                w = clf.coef_[0].astype(np.float32)
                b = float(clf.intercept_[0])
                coef[c1] = w
                intercept[c1] = b
                coef[c0] = -w
                intercept[c0] = -b
            else:
                for row_i, cls_idx in enumerate(clf.classes_):
                    coef[int(cls_idx)] = clf.coef_[row_i].astype(np.float32)
                    intercept[int(cls_idx)] = float(clf.intercept_[row_i])
        else:
            backend = "numpy_ridge"
            coef, intercept, train_acc = _train_numpy_fallback(x_std[tr_idx], y_all[tr_idx], len(LABEL_NAMES))
            preds_va = (x_std[va_idx] @ coef.T + intercept).argmax(axis=1)
            val_acc = float((preds_va == y_all[va_idx]).mean())

    sess_mat = ((np.vstack(session_embs) - mu) / sigma).astype(np.float32)
    neighbors, ae_proj = _autoencoder_similarity(session_names, sess_mat, bottleneck_dim=8)

    q_clf = quantize_int8_per_tensor(coef)
    q_ae = quantize_int8_per_tensor(ae_proj)

    report = {
        "status": "ok",
        "version": "seq_v1",
        "seed": SEED,
        "backend": backend,
        "sessions_used": len(session_names),
        "windows_total": int(x_all.shape[0]),
        "window_len": window_len,
        "stride": stride,
        "feature_names": list(FEATURE_NAMES),
        "label_names": list(LABEL_NAMES),
        "label_counts": label_counts,
        "embedding_dim": int(x_all.shape[1]),
        "metrics": {
            "train_accuracy": round(train_acc, 4),
            "val_accuracy": round(val_acc, 4),
        },
        "autoencoder": {
            "bottleneck_dim": int(ae_proj.shape[1]),
            "similar_sessions": neighbors,
            "proj_int8_stats": {k: v for k, v in q_ae.items() if k != "q_int8"},
        },
        "quantization_int8": {
            "classifier_stats": {k: v for k, v in q_clf.items() if k != "q_int8"},
            "classifier_scale": q_clf["scale"],
            "classifier_shape": q_clf["shape"],
            "classifier_q_int8": q_clf["q_int8"],
            "classifier_bias": [round(float(b), 6) for b in intercept.tolist()],
        },
        "norm_mean": [round(float(v), 6) for v in mu.ravel().tolist()],
        "norm_std": [round(float(v), 6) for v in sigma.ravel().tolist()],
        "onnx_exported": False,
        "onnx_note": "Compact INT8 JSON artifact saved; ONNX export skipped (no skl2onnx export performed).",
    }
    _save_json(out_path, report)
    return report


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Train Level 3 sequence model on .adraw sessions.")
    parser.add_argument("--sessions", default="data/sessions")
    parser.add_argument("--out", default="data/models/seq_v1.json")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    res = train_sequence_pipeline(args.sessions, args.out)
    if args.json:
        summary = {k: v for k, v in res.items() if k not in ("norm_mean", "norm_std", "quantization_int8")}
        if "quantization_int8" in res:
            summary["quantization_int8"] = res["quantization_int8"].get("classifier_stats")
        print(json.dumps(summary, indent=2))
    else:
        print(
            f"SEQ MODEL: status={res.get('status')} sessions={res.get('sessions_used')} "
            f"windows={res.get('windows_total')} backend={res.get('backend', 'n/a')} "
            f"onnx={res.get('onnx_exported')}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

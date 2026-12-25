"""Pure-stdlib kinematic and smoothness feature extraction for `.adraw` telemetry."""

from __future__ import annotations

import math
import statistics
from typing import Sequence

from ml.adraw_reader import (
    FLAG_ON_TARGET,
    FLAG_SHOT_EVENT,
    FLAG_SWITCH_FLIP,
    SCENARIO_NAMES,
    SCENARIO_PILLARS,
    AdRawSession,
    AdTelemSample,
)

DEFAULT_RESAMPLE_HZ = 250.0
DEFAULT_SPARC_FC_HZ = 10.0
DEFAULT_SPARC_AMP_TH = 0.05
MAX_SPARC_FFT_SIZE = 16384
MIN_VALID_DT_NS = 50_000  # 50 us: below 8 kHz (125 us); prevents batched QPC timestamp spikes


def _safe_float(value: float, digits: int = 6) -> float:
    if not math.isfinite(value):
        return 0.0
    return round(float(value), digits)


def _wrap_delta_deg(delta: float) -> float:
    """Wrap an angular yaw delta into [-180, 180)."""
    return (delta + 180.0) % 360.0 - 180.0


def _angular_error_deg(cam_yaw: float, cam_pitch: float, tgt_yaw: float, tgt_pitch: float) -> float:
    return math.hypot(_wrap_delta_deg(cam_yaw - tgt_yaw), cam_pitch - tgt_pitch)


def compute_angular_speed_profile(
    samples: Sequence[AdTelemSample],
) -> tuple[list[float], list[float]]:
    """Compute camera angular speed (deg/s) and relative timestamps (s), skipping dt < 50 us."""
    if len(samples) < 2:
        return [], []

    t0_ns = samples[0].t_ns
    times_s: list[float] = []
    speeds: list[float] = []
    prev = samples[0]
    for curr in samples[1:]:
        dt_ns = curr.t_ns - prev.t_ns
        if dt_ns < MIN_VALID_DT_NS:
            continue
        dt_s = dt_ns * 1e-9
        dyaw = _wrap_delta_deg(curr.cam_yaw - prev.cam_yaw)
        dpitch = curr.cam_pitch - prev.cam_pitch
        speed = math.hypot(dyaw, dpitch) / dt_s
        times_s.append((curr.t_ns - t0_ns) * 1e-9)
        speeds.append(speed)
        prev = curr
    return times_s, speeds


def resample_uniform(
    times_s: Sequence[float],
    values: Sequence[float],
    rate_hz: float = DEFAULT_RESAMPLE_HZ,
) -> list[float]:
    """Linearly resample a time-series onto a uniform grid at `rate_hz`."""
    if rate_hz <= 0.0 or len(times_s) < 2 or len(times_s) != len(values):
        return []

    t_start = times_s[0]
    t_end = times_s[-1]
    duration = t_end - t_start
    if duration <= 0.0:
        return []

    step = 1.0 / rate_hz
    n_out = int(math.floor(duration / step)) + 1
    if n_out < 2:
        return [values[0], values[-1]]

    out: list[float] = []
    idx = 0
    last = len(times_s) - 1
    for i in range(n_out):
        t = t_start + i * step
        while idx < last - 1 and times_s[idx + 1] < t:
            idx += 1
        t0 = times_s[idx]
        t1 = times_s[idx + 1]
        if t1 <= t0:
            out.append(values[idx])
        else:
            alpha = (t - t0) / (t1 - t0)
            if alpha < 0.0:
                alpha = 0.0
            elif alpha > 1.0:
                alpha = 1.0
            out.append(values[idx] + alpha * (values[idx + 1] - values[idx]))
    return out


def _fft_magnitudes_radix2(real_signal: Sequence[float], n_fft: int) -> list[float]:
    """Pure-Python iterative Cooley-Tukey radix-2 FFT returning half-spectrum magnitudes."""
    re = [0.0] * n_fft
    im = [0.0] * n_fft
    copy_len = min(len(real_signal), n_fft)
    for i in range(copy_len):
        re[i] = real_signal[i]

    # Bit-reversal permutation.
    j = 0
    for i in range(1, n_fft):
        bit = n_fft >> 1
        while j & bit:
            j ^= bit
            bit >>= 1
        j ^= bit
        if i < j:
            re[i], re[j] = re[j], re[i]

    # Butterfly stages.
    size = 2
    while size <= n_fft:
        half = size >> 1
        angle = -2.0 * math.pi / size
        w_step_r = math.cos(angle)
        w_step_i = math.sin(angle)
        for start in range(0, n_fft, size):
            wr = 1.0
            wi = 0.0
            for k in range(half):
                u_idx = start + k
                v_idx = u_idx + half
                tr = wr * re[v_idx] - wi * im[v_idx]
                ti = wr * im[v_idx] + wi * re[v_idx]
                re[v_idx] = re[u_idx] - tr
                im[v_idx] = im[u_idx] - ti
                re[u_idx] += tr
                im[u_idx] += ti
                wr, wi = wr * w_step_r - wi * w_step_i, wr * w_step_i + wi * w_step_r
        size <<= 1

    half_n = (n_fft >> 1) + 1
    return [math.hypot(re[i], im[i]) for i in range(half_n)]


def _next_pow2(value: int) -> int:
    power = 1
    while power < value:
        power <<= 1
    return power


def compute_sparc(
    speeds: Sequence[float],
    sample_rate_hz: float = DEFAULT_RESAMPLE_HZ,
    padlevel: int = 4,
    fc: float = DEFAULT_SPARC_FC_HZ,
    amp_th: float = DEFAULT_SPARC_AMP_TH,
) -> float:
    """Spectral Arc Length (Balasubramanian et al., 2015). Closer to 0 means smoother."""
    n = len(speeds)
    if n < 4 or sample_rate_hz <= 0.0:
        return 0.0
    if max(abs(v) for v in speeds) <= 1e-9:
        return 0.0

    # Downsample gracefully if a long session would exceed our FFT cap.
    working = speeds
    fs = sample_rate_hz
    if n > MAX_SPARC_FFT_SIZE:
        stride = int(math.ceil(n / MAX_SPARC_FFT_SIZE))
        working = [
            sum(speeds[i : i + stride]) / len(speeds[i : i + stride])
            for i in range(0, n, stride)
        ]
        fs = sample_rate_hz / stride
        n = len(working)

    n_fft = _next_pow2(n) << max(0, padlevel)
    if n_fft > MAX_SPARC_FFT_SIZE:
        n_fft = _next_pow2(n)
    if n_fft > MAX_SPARC_FFT_SIZE:
        n_fft = MAX_SPARC_FFT_SIZE

    mags = _fft_magnitudes_radix2(working, n_fft)
    if not mags:
        return 0.0
    denom = mags[0] if mags[0] > 1e-12 else max(mags)
    if denom <= 1e-12:
        return 0.0

    df = fs / n_fft
    max_bin = min(len(mags) - 1, int(math.floor(fc / df)))
    if max_bin < 1:
        return 0.0

    norm_mag = [mags[i] / denom for i in range(max_bin + 1)]
    cutoff_bin = 1
    for i in range(max_bin, -1, -1):
        if norm_mag[i] >= amp_th:
            cutoff_bin = max(1, i)
            break

    freq_span = cutoff_bin * df
    if freq_span <= 1e-12:
        return 0.0

    df_norm = df / freq_span
    arc = 0.0
    for i in range(cutoff_bin):
        dm = norm_mag[i + 1] - norm_mag[i]
        arc += math.hypot(df_norm, dm)
    return -arc


def _gradient(values: Sequence[float], dt: float) -> list[float]:
    n = len(values)
    if n < 2 or dt <= 0.0:
        return [0.0] * n
    out = [0.0] * n
    out[0] = (values[1] - values[0]) / dt
    for i in range(1, n - 1):
        out[i] = (values[i + 1] - values[i - 1]) / (2.0 * dt)
    out[-1] = (values[-1] - values[-2]) / dt
    return out


def compute_log_dimensionless_jerk(
    speeds: Sequence[float],
    sample_rate_hz: float = DEFAULT_RESAMPLE_HZ,
) -> float:
    """Log dimensionless jerk (LDLJ) from speed profile. Closer to 0 means smoother."""
    n = len(speeds)
    if n < 4 or sample_rate_hz <= 0.0:
        return 0.0

    dt = 1.0 / sample_rate_hz
    duration = (n - 1) * dt
    v_peak = max(abs(v) for v in speeds)
    if duration <= 0.0 or v_peak <= 1e-6:
        return 0.0

    accel = _gradient(speeds, dt)
    jerk = _gradient(accel, dt)

    integral = 0.0
    for i in range(n - 1):
        integral += 0.5 * (jerk[i] * jerk[i] + jerk[i + 1] * jerk[i + 1]) * dt

    dj = (duration**3 / (v_peak**2)) * integral
    return -math.log(max(dj, 1e-12))


def compute_flick_overshoot_metrics(samples: Sequence[AdTelemSample]) -> dict[str, float | int]:
    """Segment discrete flicks via bit1 (shot/kill) and bit3 (switch/flip) flags."""
    if len(samples) < 2:
        return {
            "flick_count": 0,
            "mean_signed_error_ratio": 0.0,
            "mean_peak_overshoot_ratio": 0.0,
            "overshoot_rate": 0.0,
            "undershoot_rate": 0.0,
            "mean_shot_error_deg": 0.0,
            "mean_segment_ms": 0.0,
            "path_efficiency": 0.0,
        }

    shot_ratios: list[float] = []
    peak_ratios: list[float] = []
    shot_errors_deg: list[float] = []
    segment_ms: list[float] = []
    efficiencies: list[float] = []
    overshoots = 0
    undershoots = 0

    seg_start = 0
    for i in range(1, len(samples)):
        flags = samples[i].flags
        if flags & FLAG_SWITCH_FLIP:
            seg_start = i
            continue
        if not (flags & FLAG_SHOT_EVENT):
            continue

        start_s = samples[seg_start]
        end_s = samples[i]
        init_dyaw = _wrap_delta_deg(end_s.tgt_yaw - start_s.cam_yaw)
        init_dpitch = end_s.tgt_pitch - start_s.cam_pitch
        dist0 = math.hypot(init_dyaw, init_dpitch)
        if dist0 >= 0.25 and i > seg_start:
            ux = init_dyaw / dist0
            uy = init_dpitch / dist0
            max_along = -1e9
            path_len = 0.0
            prev = start_s
            for s in samples[seg_start + 1 : i + 1]:
                err_y = _wrap_delta_deg(s.cam_yaw - end_s.tgt_yaw)
                err_p = s.cam_pitch - end_s.tgt_pitch
                along = err_y * ux + err_p * uy
                if along > max_along:
                    max_along = along
                path_len += math.hypot(
                    _wrap_delta_deg(s.cam_yaw - prev.cam_yaw),
                    s.cam_pitch - prev.cam_pitch,
                )
                prev = s

            shot_along = (
                _wrap_delta_deg(end_s.cam_yaw - end_s.tgt_yaw) * ux
                + (end_s.cam_pitch - end_s.tgt_pitch) * uy
            )
            shot_ratio = shot_along / dist0
            peak_ratio = max_along / dist0
            shot_ratios.append(shot_ratio)
            peak_ratios.append(peak_ratio)
            shot_errors_deg.append(
                _angular_error_deg(end_s.cam_yaw, end_s.cam_pitch, end_s.tgt_yaw, end_s.tgt_pitch)
            )
            dt_ms = (end_s.t_ns - start_s.t_ns) * 1e-6
            if dt_ms > 0.0:
                segment_ms.append(dt_ms)
            efficiencies.append(path_len / dist0)
            if peak_ratio > 0.05 or shot_ratio > 0.05:
                overshoots += 1
            elif shot_ratio < -0.05:
                undershoots += 1

        seg_start = i

    count = len(shot_ratios)
    if count == 0:
        return {
            "flick_count": 0,
            "mean_signed_error_ratio": 0.0,
            "mean_peak_overshoot_ratio": 0.0,
            "overshoot_rate": 0.0,
            "undershoot_rate": 0.0,
            "mean_shot_error_deg": 0.0,
            "mean_segment_ms": 0.0,
            "path_efficiency": 0.0,
        }

    return {
        "flick_count": count,
        "mean_signed_error_ratio": _safe_float(statistics.fmean(shot_ratios), 4),
        "mean_peak_overshoot_ratio": _safe_float(statistics.fmean(peak_ratios), 4),
        "overshoot_rate": _safe_float(overshoots / count, 4),
        "undershoot_rate": _safe_float(undershoots / count, 4),
        "mean_shot_error_deg": _safe_float(statistics.fmean(shot_errors_deg), 4),
        "mean_segment_ms": _safe_float(statistics.fmean(segment_ms), 2) if segment_ms else 0.0,
        "path_efficiency": _safe_float(statistics.fmean(efficiencies), 4),
    }


def compute_tracking_metrics(samples: Sequence[AdTelemSample]) -> dict[str, float | None]:
    """Compute time-on-target %, angular RMSE, signed lag bias, and reactive latency."""
    if not samples:
        return {
            "time_on_target_pct": 0.0,
            "angular_rmse_deg": 0.0,
            "signed_lag_bias_deg": 0.0,
            "reactive_latency_ms": None,
        }

    on_target_count = 0
    sq_err_sum = 0.0
    lag_values: list[float] = []

    for i, curr in enumerate(samples):
        if curr.flags & FLAG_ON_TARGET:
            on_target_count += 1
        err = _angular_error_deg(curr.cam_yaw, curr.cam_pitch, curr.tgt_yaw, curr.tgt_pitch)
        sq_err_sum += err * err

        if i == 0:
            continue
        prev = samples[i - 1]
        dt_ns = curr.t_ns - prev.t_ns
        if dt_ns <= 0:
            continue
        dt_s = dt_ns * 1e-9
        tv_y = _wrap_delta_deg(curr.tgt_yaw - prev.tgt_yaw) / dt_s
        tv_p = (curr.tgt_pitch - prev.tgt_pitch) / dt_s
        tv_norm = math.hypot(tv_y, tv_p)
        if tv_norm >= 1.0:
            ux = tv_y / tv_norm
            uy = tv_p / tv_norm
            ey = _wrap_delta_deg(curr.cam_yaw - curr.tgt_yaw)
            ep = curr.cam_pitch - curr.tgt_pitch
            # Negative = camera behind target (lag), Positive = camera ahead (lead).
            lag_values.append(ey * ux + ep * uy)

    # Estimate reactive direction-change latency from bit3 flips,
    # falling back to horizontal target velocity reversals when bit3 is absent.
    latencies_ms: list[float] = []
    has_flip_flags = any(bool(s.flags & FLAG_SWITCH_FLIP) for s in samples)
    if has_flip_flags:
        for i in range(1, len(samples) - 1):
            if not (samples[i].flags & FLAG_SWITCH_FLIP):
                continue
            flip_t = samples[i].t_ns
            j_end = min(len(samples) - 1, i + 1)
            dt_t = (samples[j_end].t_ns - samples[i].t_ns) * 1e-9
            if dt_t <= 0.0:
                continue
            ntv_y = _wrap_delta_deg(samples[j_end].tgt_yaw - samples[i].tgt_yaw) / dt_t
            ntv_p = (samples[j_end].tgt_pitch - samples[i].tgt_pitch) / dt_t
            ntv_norm = math.hypot(ntv_y, ntv_p)
            if ntv_norm < 1.0:
                continue
            for k in range(i + 1, len(samples)):
                elapsed_ms = (samples[k].t_ns - flip_t) * 1e-6
                if elapsed_ms > 600.0:
                    break
                dt_k = (samples[k].t_ns - samples[k - 1].t_ns) * 1e-9
                if dt_k <= 0.0:
                    continue
                cv_y = _wrap_delta_deg(samples[k].cam_yaw - samples[k - 1].cam_yaw) / dt_k
                cv_p = (samples[k].cam_pitch - samples[k - 1].cam_pitch) / dt_k
                if (cv_y * ntv_y + cv_p * ntv_p) > 0.0 and math.hypot(cv_y, cv_p) >= 2.0:
                    latencies_ms.append(elapsed_ms)
                    break
    else:
        prev_t_ns = samples[0].t_ns
        prev_ty = samples[0].tgt_yaw
        prev_cy = samples[0].cam_yaw
        prev_tvx = 0.0
        flip_t_ns: int | None = None
        flip_dir = 0.0
        for s in samples[1:]:
            dt_ms = (s.t_ns - prev_t_ns) * 1e-6
            if dt_ms < 8.0:
                continue
            dt_s = dt_ms * 1e-3
            tvx = _wrap_delta_deg(s.tgt_yaw - prev_ty) / dt_s
            cvx = _wrap_delta_deg(s.cam_yaw - prev_cy) / dt_s
            if abs(tvx) < 250.0:
                if abs(prev_tvx) >= 4.0 and abs(tvx) >= 4.0 and (prev_tvx * tvx) < 0.0:
                    if flip_t_ns is None or (s.t_ns - flip_t_ns) * 1e-6 >= 100.0:
                        flip_t_ns = s.t_ns
                        flip_dir = 1.0 if tvx > 0.0 else -1.0
                if flip_t_ns is not None:
                    elapsed_ms = (s.t_ns - flip_t_ns) * 1e-6
                    if elapsed_ms > 600.0:
                        flip_t_ns = None
                    elif elapsed_ms > 0.0 and (cvx * flip_dir) >= 2.0:
                        latencies_ms.append(elapsed_ms)
                        flip_t_ns = None
                if abs(tvx) >= 4.0:
                    prev_tvx = tvx
            else:
                flip_t_ns = None
                prev_tvx = 0.0
            prev_t_ns = s.t_ns
            prev_ty = s.tgt_yaw
            prev_cy = s.cam_yaw

    n = len(samples)
    return {
        "time_on_target_pct": _safe_float(100.0 * on_target_count / n, 3),
        "angular_rmse_deg": _safe_float(math.sqrt(sq_err_sum / n), 4),
        "signed_lag_bias_deg": _safe_float(statistics.fmean(lag_values), 4) if lag_values else 0.0,
        "reactive_latency_ms": _safe_float(statistics.fmean(latencies_ms), 2)
        if latencies_ms
        else None,
    }


def compute_fatigue_trend(samples: Sequence[AdTelemSample]) -> dict[str, float | bool | list[float]]:
    """Split session into 4 quarters and compare Q4 vs Q1 for RMSE, speed, and ToT drift."""
    n = len(samples)
    if n < 8:
        return {
            "quarter_rmse_deg": [0.0, 0.0, 0.0, 0.0],
            "quarter_speed_deg_s": [0.0, 0.0, 0.0, 0.0],
            "quarter_tot_pct": [0.0, 0.0, 0.0, 0.0],
            "rmse_delta_q4_q1": 0.0,
            "speed_delta_q4_q1": 0.0,
            "tot_delta_q4_q1": 0.0,
            "fatigue_detected": False,
        }

    q_rmse: list[float] = []
    q_speed: list[float] = []
    q_tot: list[float] = []
    for q in range(4):
        lo = (q * n) // 4
        hi = ((q + 1) * n) // 4
        chunk = samples[lo:hi]
        sq_err = sum(
            _angular_error_deg(s.cam_yaw, s.cam_pitch, s.tgt_yaw, s.tgt_pitch) ** 2 for s in chunk
        )
        on_t = sum(1 for s in chunk if s.flags & FLAG_ON_TARGET)
        _, spd = compute_angular_speed_profile(chunk)
        q_rmse.append(_safe_float(math.sqrt(sq_err / len(chunk)), 4))
        q_speed.append(_safe_float(statistics.fmean(spd), 2) if spd else 0.0)
        q_tot.append(_safe_float(100.0 * on_t / len(chunk), 2))

    rmse_delta = q_rmse[3] - q_rmse[0]
    speed_delta = q_speed[3] - q_speed[0]
    tot_delta = q_tot[3] - q_tot[0]
    fatigue_detected = bool(rmse_delta > 0.5 or tot_delta < -5.0)
    return {
        "quarter_rmse_deg": q_rmse,
        "quarter_speed_deg_s": q_speed,
        "quarter_tot_pct": q_tot,
        "rmse_delta_q4_q1": _safe_float(rmse_delta, 4),
        "speed_delta_q4_q1": _safe_float(speed_delta, 2),
        "tot_delta_q4_q1": _safe_float(tot_delta, 2),
        "fatigue_detected": fatigue_detected,
    }


def extract_session_features(
    session: AdRawSession,
    resample_hz: float = DEFAULT_RESAMPLE_HZ,
) -> dict[str, object]:
    """Extract a clean, JSON-serializable kinematic feature dictionary for one session."""
    hdr = session.header
    samples = session.samples
    times_s, raw_speeds = compute_angular_speed_profile(samples)
    uniform_speeds = resample_uniform(times_s, raw_speeds, rate_hz=resample_hz)

    duration_s = (times_s[-1] - times_s[0]) if len(times_s) >= 2 else 0.0
    sample_rate_est = (len(times_s) / duration_s) if duration_s > 0.0 else 0.0

    sparc = compute_sparc(uniform_speeds, sample_rate_hz=resample_hz)
    ldlj = compute_log_dimensionless_jerk(uniform_speeds, sample_rate_hz=resample_hz)
    flick = compute_flick_overshoot_metrics(samples)
    tracking = compute_tracking_metrics(samples)
    fatigue = compute_fatigue_trend(samples)

    return {
        "file": session.path.name,
        "scenario_idx": hdr.scenario_idx,
        "scenario_name": SCENARIO_NAMES.get(hdr.scenario_idx, f"unknown_{hdr.scenario_idx}"),
        "pillar": SCENARIO_PILLARS.get(hdr.scenario_idx, "unknown"),
        "game_idx": hdr.game_idx,
        "cm_per_360": _safe_float(hdr.cm_per_360, 3),
        "vfov_deg": _safe_float(hdr.vfov_deg, 2),
        "sample_count": len(samples),
        "overflows": hdr.overflows,
        "duration_s": _safe_float(duration_s, 3),
        "sample_rate_est_hz": _safe_float(sample_rate_est, 1),
        "resample_hz": _safe_float(resample_hz, 1),
        "mean_speed_deg_s": _safe_float(statistics.fmean(raw_speeds), 2) if raw_speeds else 0.0,
        "peak_speed_deg_s": _safe_float(max(raw_speeds), 2) if raw_speeds else 0.0,
        "sparc": _safe_float(sparc, 4),
        "log_dimensionless_jerk": _safe_float(ldlj, 4),
        "flick": flick,
        "tracking": tracking,
        "fatigue": fatigue,
    }

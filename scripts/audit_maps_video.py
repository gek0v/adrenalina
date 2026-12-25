"""Headless offscreen map verifier & video generator for adrenalina (.admap).

Runs `build/adrenalina_sim.exe --dump-map-sim <map>` (real Blood MapRuntime physics,
zero window/screen capture), computes quantitative motion health diagnostics across
all maps, and renders perspective 3D MP4 videos using OpenCV + ffmpeg.
"""

from __future__ import annotations

import argparse
import csv
import io
import math
import subprocess
import sys
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Tuple

import cv2
import numpy as np


def parse_header(line: str) -> Dict[str, str]:
    meta: Dict[str, str] = {}
    for tok in line.lstrip("#MAP ").strip().split():
        if "=" in tok:
            k, v = tok.split("=", 1)
            meta[k] = v
    return meta


def run_sim(exe: Path, map_path: Path) -> Tuple[Dict[str, str], List[dict]]:
    proc = subprocess.run(
        [str(exe), "--dump-map-sim", str(map_path)],
        capture_output=True,
        text=True,
        check=True,
    )
    lines = [ln for ln in proc.stdout.splitlines() if ln.strip()]
    if not lines or not lines[0].startswith("#MAP"):
        raise RuntimeError(f"Unexpected sim output for {map_path}: {proc.stdout[:200]}")
    meta = parse_header(lines[0])
    rows = list(csv.DictReader(io.StringIO("\n".join(lines[1:]))))
    parsed = [
        {
            "t_ms": int(r["t_ms"]),
            "bot": int(r["bot"]),
            "x": float(r["x"]),
            "y": float(r["y"]),
            "z": float(r["z"]),
            "r": float(r["r"]),
            "vx": float(r["vx"]),
            "vy": float(r["vy"]),
        }
        for r in rows
    ]
    return meta, parsed


def deg_per_unit(x: float, z: float) -> float:
    return math.degrees(z / max(1.0, x * x + z * z))


def analyze_map(meta: Dict[str, str], rows: List[dict]) -> Dict[str, object]:
    motion = meta["motion"]
    wall_w = float(meta["wall_w"])
    wall_h = float(meta["wall_h"])
    rad = float(meta["radius"])
    z_dist = 22.0
    hw = max(0.5, wall_w * 0.5 - rad)
    hh = max(0.5, wall_h * 0.5 - rad)
    by_bot: Dict[int, List[dict]] = defaultdict(list)
    by_t: Dict[int, List[dict]] = defaultdict(list)
    for r in rows:
        by_bot[r["bot"]].append(r)
        by_t[r["t_ms"]].append(r)

    speeds_deg: List[float] = []
    max_stuck_s = 0.0
    wall_hits = 0
    dir_flips = 0
    oob = 0
    xs: List[float] = []
    ys: List[float] = []
    flip_intervals: List[float] = []

    for b_rows in by_bot.values():
        b_rows.sort(key=lambda r: r["t_ms"])
        stuck = 0
        prev_sign = 0
        last_flip_ms = None
        for idx, r in enumerate(b_rows):
            xs.append(r["x"])
            ys.append(r["y"])
            if abs(r["x"]) > hw + 0.08 or abs(r["y"]) > hh + 0.08:
                oob += 1
            spd_u = math.hypot(r["vx"], r["vy"])
            spd_d = spd_u * deg_per_unit(r["x"], r["z"])
            speeds_deg.append(spd_d)
            if motion != "static":
                if spd_u < 0.25:
                    stuck += 1
                    max_stuck_s = max(max_stuck_s, stuck / 30.0)
                else:
                    stuck = 0
            if idx > 0:
                prev = b_rows[idx - 1]
                near_w = abs(r["x"]) >= hw - 0.08
                prev_near_w = abs(prev["x"]) >= hw - 0.08
                if near_w and not prev_near_w:
                    wall_hits += 1
            if abs(r["vx"]) >= 0.4:
                s = 1 if r["vx"] > 0 else -1
                if prev_sign != 0 and s != prev_sign:
                    dir_flips += 1
                    if last_flip_ms is not None:
                        flip_intervals.append((r["t_ms"] - last_flip_ms) / 1000.0)
                    last_flip_ms = r["t_ms"]
                prev_sign = s

    overlaps = 0
    if int(meta.get("collision", "0")) != 0:
        for fr in by_t.values():
            for i in range(len(fr)):
                for j in range(i + 1, len(fr)):
                    d = math.hypot(fr[i]["x"] - fr[j]["x"], fr[i]["y"] - fr[j]["y"])
                    if d < (fr[i]["r"] + fr[j]["r"]) * 0.92:
                        overlaps += 1

    dur_s = max(1.0, (max(by_t.keys()) - min(by_t.keys())) / 1000.0) if by_t else 1.0
    x_span_pct = ((max(xs) - min(xs)) / max(0.5, 2.0 * hw) * 100.0) if xs else 0.0
    y_span_pct = ((max(ys) - min(ys)) / max(0.5, 2.0 * hh) * 100.0) if ys else 0.0
    mean_d = sum(speeds_deg) / max(1, len(speeds_deg))
    max_d = max(speeds_deg) if speeds_deg else 0.0
    flags: List[str] = []
    if motion != "static" and max_stuck_s >= 0.45 and motion != "peek":
        flags.append(f"STUCK({max_stuck_s:.2f}s)")
    if oob > 0:
        flags.append(f"OOB({oob})")
    if overlaps > 0:
        flags.append(f"OVERLAP({overlaps})")
    if motion in ("linear", "diagonal", "strafe_smooth") and x_span_pct < 35.0:
        flags.append(f"LOW_SPAN({x_span_pct:.0f}%)")
    if motion in ("strafe_instant", "strafe_smooth") and mean_d > 20.0:
        flags.append(f"TOO_FAST({mean_d:.1f}d/s)")
    if motion == "strafe_instant" and flip_intervals and (sum(flip_intervals) / len(flip_intervals)) < 0.34:
        flags.append(f"FAST_FLIP({sum(flip_intervals)/len(flip_intervals):.2f}s)")
    if motion == "parabolic" and y_span_pct < 40.0:
        flags.append(f"FLAT_ARC({y_span_pct:.0f}%)")
    if motion == "linear" and wall_hits == 0 and dur_s >= 8.0:
        flags.append("NO_BOUNCE")

    rad_deg = math.degrees(math.atan2(rad, z_dist)) * 2.0
    return {
        "id": meta["id"],
        "motion": motion,
        "count": int(meta["count"]),
        "dia_deg": round(rad_deg, 2),
        "mean_d_s": round(mean_d, 1),
        "max_d_s": round(max_d, 1),
        "stuck_s": round(max_stuck_s, 2),
        "flips": dir_flips,
        "avg_flip_s": round(sum(flip_intervals) / len(flip_intervals), 2) if flip_intervals else 0.0,
        "bounces": wall_hits,
        "x_pct": round(x_span_pct, 0),
        "y_pct": round(y_span_pct, 0),
        "flags": ",".join(flags) if flags else "OK",
    }


def project(x: float, y: float, z: float, w: int, h: int, hfov_deg: float) -> Tuple[int, int, float]:
    f = (w * 0.5) / math.tan(math.radians(hfov_deg * 0.5))
    zz = max(0.5, z)
    px = int(round(w * 0.5 + (x / zz) * f))
    py = int(round(h * 0.5 - (y / zz) * f))
    return px, py, f / zz


def render_mp4(meta: Dict[str, str], rows: List[dict], out_path: Path, width: int = 640, height: int = 360, fps: int = 30) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    hfov = float(meta["hfov"])
    wall_w = float(meta["wall_w"])
    wall_h = float(meta["wall_h"])
    z_dist = 22.0
    by_t: Dict[int, List[dict]] = defaultdict(list)
    for r in rows:
        by_t[r["t_ms"]].append(r)
    times = sorted(by_t.keys())
    trails: Dict[int, List[Tuple[int, int]]] = defaultdict(list)

    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "bgr24",
        "-s", f"{width}x{height}", "-r", str(fps),
        "-i", "-",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "24",
        "-pix_fmt", "yuv420p", str(out_path),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None
    try:
        for t_ms in times:
            frame = np.full((height, width, 3), (22, 16, 12), dtype=np.uint8)
            tl = project(-wall_w * 0.5, wall_h * 0.5, z_dist, width, height, hfov)
            br = project(wall_w * 0.5, -wall_h * 0.5, z_dist, width, height, hfov)
            cv2.rectangle(frame, (tl[0], tl[1]), (br[0], br[1]), (34, 28, 22), -1)
            for gx in np.linspace(-wall_w * 0.5, wall_w * 0.5, 9):
                p0 = project(float(gx), wall_h * 0.5, z_dist, width, height, hfov)
                p1 = project(float(gx), -wall_h * 0.5, z_dist, width, height, hfov)
                cv2.line(frame, (p0[0], p0[1]), (p1[0], p1[1]), (52, 42, 34), 1)
            for gy in np.linspace(-wall_h * 0.5, wall_h * 0.5, 5):
                p0 = project(-wall_w * 0.5, float(gy), z_dist, width, height, hfov)
                p1 = project(wall_w * 0.5, float(gy), z_dist, width, height, hfov)
                cv2.line(frame, (p0[0], p0[1]), (p1[0], p1[1]), (52, 42, 34), 1)
            cv2.rectangle(frame, (tl[0], tl[1]), (br[0], br[1]), (120, 100, 75), 1)

            cur_bots = by_t[t_ms]
            speeds = []
            for b in cur_bots:
                px, py, scale = project(b["x"], b["y"], b["z"], width, height, hfov)
                rad_px = max(2, int(round(b["r"] * scale)))
                tr = trails[b["bot"]]
                tr.append((px, py))
                if len(tr) > 24:
                    tr.pop(0)
                for k in range(1, len(tr)):
                    alpha = k / len(tr)
                    col = (int(20 + 40 * alpha), int(120 * alpha), int(210 * alpha))
                    cv2.line(frame, tr[k - 1], tr[k], col, 1)
                cv2.circle(frame, (px, py), rad_px, (240, 210, 45), -1, cv2.LINE_AA)
                cv2.circle(frame, (px - rad_px // 4, py - rad_px // 4), max(1, rad_px // 3), (255, 248, 210), -1, cv2.LINE_AA)
                cv2.circle(frame, (px, py), rad_px, (255, 235, 160), 1, cv2.LINE_AA)
                speeds.append(math.hypot(b["vx"], b["vy"]) * deg_per_unit(b["x"], b["z"]))

            cx, cy = width // 2, height // 2
            cv2.line(frame, (cx - 5, cy), (cx + 5, cy), (90, 255, 120), 1)
            cv2.line(frame, (cx, cy - 5), (cx, cy + 5), (90, 255, 120), 1)
            avg_spd = sum(speeds) / max(1, len(speeds))
            cv2.putText(frame, f"ADRENALINA | {meta['id']} ({meta['motion']})", (10, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (235, 245, 255), 1, cv2.LINE_AA)
            cv2.putText(frame, f"t={t_ms/1000.0:4.1f}s  spd={avg_spd:4.1f} deg/s  bots={len(cur_bots)}  wall={wall_w:.0f}x{wall_h:.0f}  hfov={hfov:.0f}", (10, 42), cv2.FONT_HERSHEY_SIMPLEX, 0.43, (150, 210, 245), 1, cv2.LINE_AA)
            proc.stdin.write(frame.tobytes())
    finally:
        proc.stdin.close()
        proc.wait()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", default="build/adrenalina_sim.exe")
    ap.add_argument("--maps-dir", default="maps")
    ap.add_argument("--out-dir", default="build/map_videos")
    ap.add_argument("--render", nargs="*", help="Map IDs to render as MP4 (or 'all' / 'flagged')")
    args = ap.parse_args()

    exe = Path(args.exe)
    maps = sorted(Path(args.maps_dir).glob("*.admap"))
    out_dir = Path(args.out_dir)
    results = []
    cached = {}
    for mp in maps:
        meta, rows = run_sim(exe, mp)
        info = analyze_map(meta, rows)
        results.append(info)
        cached[info["id"]] = (meta, rows, info)

    print(f"{'ID':22s} {'MOTION':15s} {'N':>2s} {'DIA':>5s} {'AVG':>5s} {'MAX':>5s} {'STK':>5s} {'FLP':>3s} {'TFLP':>5s} {'BNC':>3s} {'X%':>4s} {'Y%':>4s}  FLAGS")
    print("-" * 105)
    for r in results:
        print(f"{r['id']:22s} {r['motion']:15s} {r['count']:2d} {r['dia_deg']:5.2f} {r['mean_d_s']:5.1f} {r['max_d_s']:5.1f} {r['stuck_s']:5.2f} {r['flips']:3d} {r['avg_flip_s']:5.2f} {r['bounces']:3d} {r['x_pct']:4.0f} {r['y_pct']:4.0f}  {r['flags']}")

    wanted = set(args.render or [])
    if "all" in wanted:
        to_render = list(cached.keys())
    else:
        picked = [mid for mid in wanted if mid in cached]
        if "flagged" in wanted:
            picked.extend([mid for mid, (_, _, info) in cached.items() if info["flags"] != "OK" and mid not in picked])
        to_render = picked
    for mid in to_render:
        meta, rows, _ = cached[mid]
        mp4 = out_dir / f"{mid}.mp4"
        render_mp4(meta, rows, mp4)
        print(f"RENDERED: {mp4}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

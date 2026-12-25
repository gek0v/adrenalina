"""Record the native silky-smooth --demo showcase of adrenalina (Windows only).

All aiming and choreography run natively inside adrenalina.exe (--demo) with
exact target coordinates and minimum-jerk S-curves (100% accuracy, zero jitter).
This script simply launches the app, records the client area at 60 fps via
ffmpeg, waits for auto-exit, and builds assets/demo.mp4 + assets/demo.gif.
"""

from __future__ import annotations

import argparse
import ctypes
from ctypes import wintypes
import shutil
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
EXE = REPO / "build" / "adrenalina.exe"
DEFAULT_MP4 = REPO / "assets" / "demo.mp4"
DEFAULT_GIF = REPO / "assets" / "demo.gif"

SW_RESTORE = 9
HWND_TOPMOST = -1
HWND_NOTOPMOST = -2
SWP_NOSIZE = 0x0001
SWP_SHOWWINDOW = 0x0040

user32 = ctypes.windll.user32
user32.SetProcessDPIAware()


class RECT(ctypes.Structure):
    _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                ("right", ctypes.c_long), ("bottom", ctypes.c_long)]


class POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


def find_hwnd_for_pid(target_pid: int) -> int | None:
    found: list[int] = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
    def enum_cb(hwnd, _lp):
        if not user32.IsWindowVisible(hwnd):
            return True
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value == target_pid:
            rc = RECT()
            user32.GetClientRect(hwnd, ctypes.byref(rc))
            if (rc.right - rc.left) >= 400 and (rc.bottom - rc.top) >= 300:
                found.append(hwnd)
                return False
        return True

    user32.EnumWindows(enum_cb, 0)
    return found[0] if found else None


def place_and_measure(hwnd: int) -> tuple[int, int, int, int]:
    user32.ShowWindow(hwnd, SW_RESTORE)
    # Center cleanly on primary monitor so capture never clips off-screen
    sw = user32.GetSystemMetrics(0)
    sh = user32.GetSystemMetrics(1)
    wx = max(20, (sw - 1296) // 2)
    wy = max(20, (sh - 759) // 2)
    user32.SetWindowPos(hwnd, HWND_TOPMOST, wx, wy, 0, 0, SWP_NOSIZE | SWP_SHOWWINDOW)
    user32.SetForegroundWindow(hwnd)
    time.sleep(0.30)
    rc = RECT()
    user32.GetClientRect(hwnd, ctypes.byref(rc))
    pt = POINT(0, 0)
    user32.ClientToScreen(hwnd, ctypes.byref(pt))
    return pt.x, pt.y, rc.right - rc.left, rc.bottom - rc.top


def start_ffmpeg(left: int, top: int, w: int, h: int, fps: int, mp4_path: Path) -> subprocess.Popen:
    mp4_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "gdigrab", "-framerate", str(fps), "-draw_mouse", "0",
        "-offset_x", str(left), "-offset_y", str(top), "-video_size", f"{w}x{h}",
        "-i", "desktop",
        "-c:v", "libx264", "-preset", "fast", "-crf", "18",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        str(mp4_path),
    ]
    return subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)


def stop_ffmpeg(ff: subprocess.Popen) -> None:
    try:
        if ff.stdin:
            ff.stdin.write(b"q\n")
            ff.stdin.flush()
        ff.wait(timeout=10)
    except Exception:
        ff.kill()
        try:
            ff.wait(timeout=3)
        except Exception:
            pass


def build_gif(mp4_path: Path, gif_path: Path, width: int = 640, fps: int = 10) -> None:
    vf = (
        f"fps={fps},scale={width}:-1:flags=lanczos,"
        "split[s0][s1];[s0]palettegen=max_colors=64:stats_mode=diff[p];"
        "[s1][p]paletteuse=dither=none"
    )
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4_path), "-vf", vf, str(gif_path)], check=True)


def main() -> int:
    ap = argparse.ArgumentParser(description="Record adrenalina native --demo showcase.")
    ap.add_argument("--mp4", type=Path, default=DEFAULT_MP4)
    ap.add_argument("--gif", type=Path, default=DEFAULT_GIF)
    ap.add_argument("--fps", type=int, default=60)
    ap.add_argument("--with-audio", action="store_true", help="Do not mute demo audio")
    ap.add_argument("--no-gif", action="store_true")
    args = ap.parse_args()

    if not EXE.is_file():
        print(f"Missing executable: {EXE}", file=sys.stderr)
        return 1
    if not shutil.which("ffmpeg"):
        print("ffmpeg not found on PATH", file=sys.stderr)
        return 1

    flag = "--demo" if args.with_audio else "--demo-mute"
    proc = subprocess.Popen([str(EXE), flag], cwd=str(REPO))
    ff: subprocess.Popen | None = None
    try:
        hwnd = None
        for _ in range(40):
            time.sleep(0.1)
            hwnd = find_hwnd_for_pid(proc.pid)
            if hwnd:
                break
        if not hwnd:
            print("Failed to find adrenalina window", file=sys.stderr)
            return 1
        left, top, w, h = place_and_measure(hwnd)
        print(f"Recording {w}x{h} @ {args.fps}fps from ({left},{top})...")
        ff = start_ffmpeg(left, top, w, h, args.fps, args.mp4)
        # Wait cleanly for native --demo tour to finish (~33s)
        proc.wait(timeout=60)
        time.sleep(0.25)
    finally:
        if ff is not None:
            stop_ffmpeg(ff)
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()

    if args.mp4.is_file() and args.mp4.stat().st_size > 0:
        print(f"MP4 OK: {args.mp4} ({args.mp4.stat().st_size:,} bytes)")
        if not args.no_gif:
            build_gif(args.mp4, args.gif)
            print(f"GIF OK: {args.gif} ({args.gif.stat().st_size:,} bytes)")
        return 0
    print("Recording failed", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())

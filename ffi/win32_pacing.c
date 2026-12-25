#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>
#include <stdint.h>
#include "ad_host.h"

extern HWND ad_internal_hwnd(void);
extern int32_t ad_internal_is_focused(void);
extern void ad_internal_reapply_cursor_lock(void);
extern uint64_t ad_internal_qpc_ns(void);

static int32_t g_fullscreen = 0;
static DWORD g_saved_style = 0;
static WINDOWPLACEMENT g_saved_wp = { sizeof(WINDOWPLACEMENT) };
static uint64_t g_cap_next_ns = 0;
static int32_t g_last_cap = -1;

int32_t ad_host_is_fullscreen(void) {
    return g_fullscreen;
}

void ad_host_set_fullscreen(int32_t fullscreen) {
    HWND hwnd = ad_internal_hwnd();
    if (!hwnd) return;
    int32_t want = fullscreen ? 1 : 0;
    if (want == g_fullscreen) return;

    if (want) {
        g_saved_style = (DWORD)GetWindowLongW(hwnd, GWL_STYLE);
        g_saved_wp.length = sizeof(WINDOWPLACEMENT);
        GetWindowPlacement(hwnd, &g_saved_wp);
        HMONITOR mon = MonitorFromWindow(hwnd, MONITOR_DEFAULTTONEAREST);
        MONITORINFO mi = { sizeof(MONITORINFO) };
        if (mon && GetMonitorInfoW(mon, &mi)) {
            int x = mi.rcMonitor.left;
            int y = mi.rcMonitor.top;
            int w = mi.rcMonitor.right - mi.rcMonitor.left;
            int h = mi.rcMonitor.bottom - mi.rcMonitor.top;
            SetWindowLongW(hwnd, GWL_STYLE, (LONG)((g_saved_style & ~(WS_OVERLAPPEDWINDOW)) | WS_POPUP | WS_VISIBLE));
            SetWindowPos(hwnd, HWND_TOP, x, y, w, h, SWP_FRAMECHANGED | SWP_NOOWNERZORDER);
            g_fullscreen = 1;
            ad_internal_reapply_cursor_lock();
            ad_internal_logf(0, "WIN32", "Entered borderless fullscreen (%dx%d)", w, h);
        } else {
            ad_internal_logf(1, "WIN32", "GetMonitorInfoW failed, staying windowed");
        }
    } else {
        DWORD restore_style = g_saved_style ? g_saved_style : WS_OVERLAPPEDWINDOW;
        SetWindowLongW(hwnd, GWL_STYLE, (LONG)(restore_style | WS_VISIBLE));
        if (g_saved_wp.length == sizeof(WINDOWPLACEMENT)) {
            SetWindowPlacement(hwnd, &g_saved_wp);
        }
        SetWindowPos(hwnd, NULL, 0, 0, 0, 0,
                     SWP_FRAMECHANGED | SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER | SWP_NOOWNERZORDER);
        g_fullscreen = 0;
        ad_internal_reapply_cursor_lock();
        ad_internal_logf(0, "WIN32", "Returned to windowed mode");
    }
}

// Low-latency pre-input frame pacer:
// Runs BEFORE polling raw mouse input so the frame renders with the freshest possible sample
// instead of sleeping after input capture (which adds up to 1 full frame of input lag).
void ad_host_wait_frame_cap(int32_t fps_cap) {
    if (fps_cap != g_last_cap) {
        g_last_cap = fps_cap;
        g_cap_next_ns = 0;
        ad_internal_logf(0, "PERF", "FPS cap set to %d%s", fps_cap, fps_cap <= 0 ? " (unlimited)" : " Hz (hybrid sleep+spin)");
    }
    if (fps_cap <= 0) {
        if (!ad_internal_is_focused()) Sleep(4);
        return;
    }
    if (!ad_internal_is_focused()) {
        // Yield cleanly while tabbed out instead of spinning CPU during Alt-Tab transitions.
        Sleep(4);
        g_cap_next_ns = 0;
        return;
    }

    uint64_t period_ns = 1000000000ULL / (uint64_t)fps_cap;
    uint64_t now_ns = ad_internal_qpc_ns();
    if (g_cap_next_ns == 0 || now_ns >= g_cap_next_ns + period_ns * 2ULL) {
        g_cap_next_ns = now_ns + period_ns;
    }

    // Coarse Sleep(1) only when comfortably far (> 2.5 ms) from target to avoid OS jitter overshoot.
    while (now_ns + 2500000ULL < g_cap_next_ns) {
        Sleep(1);
        now_ns = ad_internal_qpc_ns();
    }
    // High-precision QPC spin for final < 2.5 ms using CPU pause hint.
    while (now_ns < g_cap_next_ns) {
        YieldProcessor();
        now_ns = ad_internal_qpc_ns();
    }
    g_cap_next_ns += period_ns;
}

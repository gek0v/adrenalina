#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>
#include <mmsystem.h>
#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "ad_host.h"

#pragma comment(lib, "user32.lib")
#pragma comment(lib, "gdi32.lib")
#pragma comment(lib, "winmm.lib")

#define AD_RAW_RING_CAP  16384u
#define AD_KEY_RING_CAP  128u
#define AD_FT_CAP        256u
#define AD_RAW_BUCKETS   10u
#define AD_RAW_BUCKET_NS 100000000ULL

static HWND g_hwnd = NULL;
static int32_t g_running = 0, g_initialized = 0, g_timer_period_set = 0;
static int32_t g_width = 1280, g_height = 720, g_focused = 0;
static int32_t g_cursor_want_locked = 0, g_cursor_clipped = 0, g_cursor_hidden = 0;
static uint64_t g_qpc_freq = 0, g_qpc_start = 0;

static FILE* g_log_file = NULL;
static uint64_t g_last_flush_ns = 0, g_last_perf_log_ns = 0;
static uint64_t g_last_raw_err_log_ns = 0, g_last_ovf_log_ns = 0;

static AdRawEvent g_raw_ring[AD_RAW_RING_CAP];
static uint32_t g_raw_head = 0, g_raw_tail = 0, g_raw_overflows = 0, g_input_errors = 0;
static uint16_t g_raw_btn_down = 0;
static int32_t g_has_last_abs = 0, g_last_abs_x = 0, g_last_abs_y = 0;
static uint32_t g_raw_buckets[AD_RAW_BUCKETS];
static uint64_t g_raw_bucket_idx = 0;

static AdKeyEvent g_key_ring[AD_KEY_RING_CAP];
static uint32_t g_key_head = 0, g_key_tail = 0;

static int32_t g_ui_x = 0, g_ui_y = 0, g_ui_wheel = 0;
static uint32_t g_ui_down = 0, g_ui_pressed = 0;

static uint64_t g_frame_count = 0, g_last_frame_ns = 0;
static int32_t g_last_vsync = 0;
static float g_ft_samples[AD_FT_CAP], g_ft_max_ms = 0.0f;
static uint32_t g_ft_count = 0, g_ft_idx = 0;

static uint64_t ad_qpc_now_ns(void) {
    LARGE_INTEGER now, freq;
    if (g_qpc_freq == 0) {
        QueryPerformanceFrequency(&freq);
        g_qpc_freq = (uint64_t)(freq.QuadPart > 0 ? freq.QuadPart : 1);
    }
    QueryPerformanceCounter(&now);
    uint64_t cur = (uint64_t)now.QuadPart;
    if (cur <= g_qpc_start) return 0;
    uint64_t elapsed = cur - g_qpc_start;
    return (elapsed / g_qpc_freq) * 1000000000ULL + ((elapsed % g_qpc_freq) * 1000000000ULL) / g_qpc_freq;
}

static const char* ad_level_str(int32_t level) {
    return (level == 1) ? "WARN" : (level == 2) ? "ERROR" : (level == 3) ? "PERF" : "INFO";
}

void ad_internal_logf(int32_t level, const char* cat, const char* fmt, ...) {
    if (!g_log_file) return;
    char msg[1024];
    va_list ap;
    va_start(ap, fmt);
    vsnprintf(msg, sizeof(msg), fmt, ap);
    va_end(ap);
    uint64_t now_ns = ad_qpc_now_ns();
    fprintf(g_log_file, "[+%8.3fms] [%s] [%s] %s\n", (double)now_ns / 1000000.0,
            ad_level_str(level), cat ? cat : "APP", msg);
    if (level >= 1 || g_frame_count < 10 || (now_ns - g_last_flush_ns) >= 500000000ULL) {
        fflush(g_log_file);
        g_last_flush_ns = now_ns;
    }
}

void ad_internal_record_d3d_err(const char* op, int32_t hr) {
    ad_internal_logf(2, "D3D11", "%s failed: hr=0x%08X", op ? op : "op", (unsigned)hr);
}

static void ad_raw_buckets_advance(uint64_t now_ns) {
    uint64_t idx = now_ns / AD_RAW_BUCKET_NS;
    if (idx <= g_raw_bucket_idx) return;
    uint64_t diff = idx - g_raw_bucket_idx;
    if (diff >= AD_RAW_BUCKETS) {
        memset(g_raw_buckets, 0, sizeof(g_raw_buckets));
    } else {
        for (uint64_t i = 1; i <= diff; ++i) g_raw_buckets[(g_raw_bucket_idx + i) % AD_RAW_BUCKETS] = 0;
    }
    g_raw_bucket_idx = idx;
}

static uint32_t ad_raw_rate_hz(uint64_t now_ns) {
    ad_raw_buckets_advance(now_ns);
    uint32_t sum = 0;
    for (uint32_t i = 0; i < AD_RAW_BUCKETS; ++i) sum += g_raw_buckets[i];
    return sum;
}

static void ad_push_raw_event(uint64_t t_ns, int32_t dx, int32_t dy, uint16_t btn_mask, uint16_t flags) {
    ad_raw_buckets_advance(t_ns);
    g_raw_buckets[g_raw_bucket_idx % AD_RAW_BUCKETS]++;
    uint32_t next = (g_raw_head + 1u) & (AD_RAW_RING_CAP - 1u);
    if (next == g_raw_tail) {
        g_raw_overflows++;
        if ((t_ns - g_last_ovf_log_ns) >= 1000000000ULL) {
            ad_internal_logf(1, "INPUT", "Raw ring buffer overflow count=%u", g_raw_overflows);
            g_last_ovf_log_ns = t_ns;
        }
        return;
    }
    g_raw_ring[g_raw_head] = (AdRawEvent){ t_ns, dx, dy, btn_mask, flags };
    g_raw_head = next;
}

static void ad_push_key_event(uint32_t vk, uint32_t ch, uint8_t down, uint8_t repeat) {
    uint32_t next = (g_key_head + 1u) & (AD_KEY_RING_CAP - 1u);
    if (next == g_key_tail) return;
    g_key_ring[g_key_head] = (AdKeyEvent){ vk, ch, down, repeat, 0 };
    g_key_head = next;
}

static void ad_process_raw_mouse(const RAWMOUSE* m, uint64_t t_ns) {
    int32_t dx = 0, dy = 0;
    if ((m->usFlags & MOUSE_MOVE_ABSOLUTE) != 0) {
        int32_t sx = GetSystemMetrics((m->usFlags & MOUSE_VIRTUAL_DESKTOP) ? SM_CXVIRTUALSCREEN : SM_CXSCREEN);
        int32_t sy = GetSystemMetrics((m->usFlags & MOUSE_VIRTUAL_DESKTOP) ? SM_CYVIRTUALSCREEN : SM_CYSCREEN);
        int32_t px = (int32_t)(((int64_t)m->lLastX * (sx > 0 ? sx : 1)) / 65536);
        int32_t py = (int32_t)(((int64_t)m->lLastY * (sy > 0 ? sy : 1)) / 65536);
        if (g_has_last_abs) { dx = px - g_last_abs_x; dy = py - g_last_abs_y; }
        g_last_abs_x = px; g_last_abs_y = py; g_has_last_abs = 1;
    } else {
        dx = (int32_t)m->lLastX;
        dy = (int32_t)m->lLastY;
    }
    uint16_t bf = m->usButtonFlags, edge = 0;
    if (bf & RI_MOUSE_LEFT_BUTTON_DOWN)   { g_raw_btn_down |= 0x0001u; edge |= 0x0100u; }
    if (bf & RI_MOUSE_LEFT_BUTTON_UP)     { g_raw_btn_down &= ~0x0001u; edge |= 0x0200u; }
    if (bf & RI_MOUSE_RIGHT_BUTTON_DOWN)  { g_raw_btn_down |= 0x0002u; edge |= 0x0400u; }
    if (bf & RI_MOUSE_RIGHT_BUTTON_UP)    { g_raw_btn_down &= ~0x0002u; edge |= 0x0800u; }
    if (bf & RI_MOUSE_MIDDLE_BUTTON_DOWN) { g_raw_btn_down |= 0x0004u; }
    if (bf & RI_MOUSE_MIDDLE_BUTTON_UP)   { g_raw_btn_down &= ~0x0004u; }
    if (dx != 0 || dy != 0 || edge != 0 || (bf & (RI_MOUSE_MIDDLE_BUTTON_DOWN | RI_MOUSE_MIDDLE_BUTTON_UP))) {
        ad_push_raw_event(t_ns, dx, dy, (uint16_t)(g_raw_btn_down | edge), m->usFlags);
    }
}

static void ad_drain_raw_input_buffer(void) {
    uint64_t raw_buf[1024]; // 8192 bytes, 8-byte aligned
    for (int iter = 0; iter < 64; ++iter) {
        UINT size = (UINT)sizeof(raw_buf);
        UINT count = GetRawInputBuffer((PRAWINPUT)raw_buf, &size, sizeof(RAWINPUTHEADER));
        if (count == 0) break;
        if (count == (UINT)-1) {
            g_input_errors++;
            uint64_t now_ns = ad_qpc_now_ns();
            if ((now_ns - g_last_raw_err_log_ns) >= 1000000000ULL) {
                ad_internal_logf(2, "INPUT", "GetRawInputBuffer failed: err=%lu count=%u",
                                 (unsigned long)GetLastError(), g_input_errors);
                g_last_raw_err_log_ns = now_ns;
            }
            break;
        }
        uint64_t t_ns = ad_qpc_now_ns();
        PRAWINPUT cur = (PRAWINPUT)raw_buf;
        uint8_t* end = (uint8_t*)raw_buf + sizeof(raw_buf);
        for (UINT i = 0; i < count; ++i) {
            if ((uint8_t*)cur + sizeof(RAWINPUTHEADER) > end || cur->header.dwSize < sizeof(RAWINPUTHEADER)) break;
            if (cur->header.dwType == RIM_TYPEMOUSE) ad_process_raw_mouse(&cur->data.mouse, t_ns);
            uintptr_t next_addr = ((uintptr_t)cur + cur->header.dwSize + 7u) & ~(uintptr_t)7u;
            cur = (PRAWINPUT)next_addr;
        }
    }
}

static void ad_update_clip_rect(int32_t recenter) {
    RECT rc;
    if (!g_hwnd || !GetClientRect(g_hwnd, &rc)) return;
    POINT tl = { rc.left, rc.top }, br = { rc.right, rc.bottom };
    ClientToScreen(g_hwnd, &tl);
    ClientToScreen(g_hwnd, &br);
    RECT screen_rc = { tl.x, tl.y, br.x, br.y };
    ClipCursor(&screen_rc);
    if (recenter) SetCursorPos((tl.x + br.x) / 2, (tl.y + br.y) / 2);
}

static void ad_apply_cursor_lock(void) {
    int32_t want = (g_cursor_want_locked && g_focused && g_hwnd != NULL) ? 1 : 0;
    if (want) {
        if (!g_cursor_clipped) {
            ad_update_clip_rect(1);
            g_cursor_clipped = 1;
            ad_internal_logf(0, "INPUT", "ClipCursor ON");
        }
        if (!g_cursor_hidden) { ShowCursor(FALSE); g_cursor_hidden = 1; }
    } else {
        if (g_cursor_clipped) {
            ClipCursor(NULL);
            g_cursor_clipped = 0;
            ad_internal_logf(0, "INPUT", "ClipCursor OFF");
        }
        if (g_cursor_hidden) { ShowCursor(TRUE); g_cursor_hidden = 0; }
    }
}

static LRESULT CALLBACK ad_wnd_proc(HWND hwnd, UINT msg, WPARAM wParam, LPARAM lParam) {
    switch (msg) {
        case WM_ERASEBKGND:
            return 1;
        case WM_PAINT:
            ValidateRect(hwnd, NULL);
            return 0;
        case WM_SIZE: {
            int32_t w = (int32_t)LOWORD(lParam), h = (int32_t)HIWORD(lParam);
            if (wParam != SIZE_MINIMIZED && w > 0 && h > 0) {
                g_width = w; g_height = h;
                ad_internal_logf(0, "WIN32", "Resize %dx%d", w, h);
                if (g_initialized) ad_d3d_resize(w, h);
                if (g_cursor_clipped) ad_update_clip_rect(0);
            }
            return 0;
        }
        case WM_MOVE:
            if (g_cursor_clipped) ad_update_clip_rect(0);
            return 0;
        case WM_SETFOCUS:
            g_focused = 1;
            ad_internal_logf(0, "WIN32", "Focus gained");
            ad_apply_cursor_lock();
            return 0;
        case WM_KILLFOCUS:
            g_focused = 0; g_ui_down = 0; g_raw_btn_down = 0;
            ad_internal_logf(0, "WIN32", "Focus lost");
            ad_apply_cursor_lock();
            return 0;
        case WM_ACTIVATE:
            if (LOWORD(wParam) == WA_INACTIVE) {
                g_focused = 0; g_ui_down = 0; g_raw_btn_down = 0;
                ad_internal_logf(0, "WIN32", "Window deactivated");
            } else {
                g_focused = 1;
                ad_internal_logf(0, "WIN32", "Window activated");
            }
            ad_apply_cursor_lock();
            return 0;
        case WM_ACTIVATEAPP:
            if (!wParam) {
                g_focused = 0; g_ui_down = 0; g_raw_btn_down = 0;
                ad_internal_logf(0, "WIN32", "App deactivated");
                ad_apply_cursor_lock();
            }
            return 0;
        case WM_MOUSEMOVE:
            g_ui_x = (int32_t)(int16_t)LOWORD(lParam); g_ui_y = (int32_t)(int16_t)HIWORD(lParam);
            return 0;
        case WM_LBUTTONDOWN:
            g_ui_x = (int32_t)(int16_t)LOWORD(lParam); g_ui_y = (int32_t)(int16_t)HIWORD(lParam);
            g_ui_down |= 1u; g_ui_pressed |= 1u;
            return 0;
        case WM_LBUTTONUP:
            g_ui_x = (int32_t)(int16_t)LOWORD(lParam); g_ui_y = (int32_t)(int16_t)HIWORD(lParam);
            g_ui_down &= ~1u;
            return 0;
        case WM_RBUTTONDOWN:
            g_ui_x = (int32_t)(int16_t)LOWORD(lParam); g_ui_y = (int32_t)(int16_t)HIWORD(lParam);
            g_ui_down |= 2u; g_ui_pressed |= 2u;
            return 0;
        case WM_RBUTTONUP:
            g_ui_x = (int32_t)(int16_t)LOWORD(lParam); g_ui_y = (int32_t)(int16_t)HIWORD(lParam);
            g_ui_down &= ~2u;
            return 0;
        case WM_MOUSEWHEEL:
            g_ui_wheel += (int32_t)(int16_t)HIWORD(wParam);
            return 0;
        case WM_KEYDOWN:
            ad_push_key_event((uint32_t)wParam, 0, 1, (uint8_t)((lParam & (1LL << 30)) ? 1 : 0));
            return 0;
        case WM_KEYUP:
            ad_push_key_event((uint32_t)wParam, 0, 0, 0);
            return 0;
        case WM_SYSKEYDOWN:
            ad_push_key_event((uint32_t)wParam, 0, 1, (uint8_t)((lParam & (1LL << 30)) ? 1 : 0));
            return DefWindowProcW(hwnd, msg, wParam, lParam); // preserve Alt+F4
        case WM_SYSKEYUP:
            ad_push_key_event((uint32_t)wParam, 0, 0, 0);
            return DefWindowProcW(hwnd, msg, wParam, lParam);
        case WM_CHAR: {
            uint32_t ch = (uint32_t)wParam;
            if (ch >= 32u || ch == 8u || ch == 13u || ch == 27u) ad_push_key_event(0, ch, 1, 0);
            return 0;
        }
        case WM_INPUT: {
            RAWINPUT ri; UINT size = sizeof(ri);
            if (GetRawInputData((HRAWINPUT)lParam, RID_INPUT, &ri, &size, sizeof(RAWINPUTHEADER)) != (UINT)-1 &&
                ri.header.dwType == RIM_TYPEMOUSE) {
                ad_process_raw_mouse(&ri.data.mouse, ad_qpc_now_ns());
            }
            return DefWindowProcW(hwnd, msg, wParam, lParam);
        }
        case WM_CLOSE:
            g_cursor_want_locked = 0; g_focused = 0; ad_apply_cursor_lock();
            g_running = 0; DestroyWindow(hwnd);
            return 0;
        case WM_DESTROY:
            g_cursor_want_locked = 0; g_focused = 0; ad_apply_cursor_lock();
            g_running = 0; PostQuitMessage(0);
            return 0;
        default:
            return DefWindowProcW(hwnd, msg, wParam, lParam);
    }
}

static int ad_cmp_float(const void* a, const void* b) {
    float fa = *(const float*)a, fb = *(const float*)b;
    return (fa > fb) - (fa < fb);
}

int32_t ad_host_init(int32_t width, int32_t height) {
    if (g_initialized) return 0;
    LARGE_INTEGER freq, now;
    QueryPerformanceFrequency(&freq); QueryPerformanceCounter(&now);
    g_qpc_freq = (uint64_t)(freq.QuadPart > 0 ? freq.QuadPart : 1);
    g_qpc_start = (uint64_t)now.QuadPart;

    CreateDirectoryA("logs", NULL);
    fopen_s(&g_log_file, "logs/adrenalina_debug.log", "w");
    ad_internal_logf(0, "INIT", "adrenalina host starting (%dx%d, qpc_freq=%llu Hz)",
                     width, height, (unsigned long long)g_qpc_freq);
    if (timeBeginPeriod(1) == TIMERR_NOERROR) g_timer_period_set = 1;

    g_width = (width >= 320) ? width : 1280;
    g_height = (height >= 240) ? height : 720;
    HINSTANCE hinst = GetModuleHandleW(NULL);
    WNDCLASSEXW wc = { 0 };
    wc.cbSize = sizeof(wc);
    wc.style = CS_HREDRAW | CS_VREDRAW;
    wc.lpfnWndProc = ad_wnd_proc;
    wc.hInstance = hinst;
    HICON app_icon_big = (HICON)LoadImageW(hinst, MAKEINTRESOURCEW(101), IMAGE_ICON, 32, 32, LR_DEFAULTCOLOR);
    HICON app_icon_sm  = (HICON)LoadImageW(hinst, MAKEINTRESOURCEW(101), IMAGE_ICON, 16, 16, LR_DEFAULTCOLOR);
    if (!app_icon_big) {
        app_icon_big = (HICON)LoadImageW(NULL, L"assets/adrenalina.ico", IMAGE_ICON, 32, 32, LR_LOADFROMFILE);
    }
    if (!app_icon_sm) {
        app_icon_sm = (HICON)LoadImageW(NULL, L"assets/adrenalina.ico", IMAGE_ICON, 16, 16, LR_LOADFROMFILE);
    }
    if (!app_icon_big) {
        wchar_t exe_path[MAX_PATH];
        DWORD n = GetModuleFileNameW(NULL, exe_path, MAX_PATH);
        if (n > 0 && n < MAX_PATH) {
            wchar_t* slash = wcsrchr(exe_path, L'\\');
            if (slash) {
                wcscpy_s(slash + 1, (size_t)(MAX_PATH - (slash + 1 - exe_path)), L"..\\assets\\adrenalina.ico");
                app_icon_big = (HICON)LoadImageW(NULL, exe_path, IMAGE_ICON, 32, 32, LR_LOADFROMFILE);
                if (!app_icon_sm) app_icon_sm = (HICON)LoadImageW(NULL, exe_path, IMAGE_ICON, 16, 16, LR_LOADFROMFILE);
            }
        }
    }
    wc.hIcon = app_icon_big;
    wc.hIconSm = app_icon_sm ? app_icon_sm : app_icon_big;
    wc.hCursor = LoadCursorW(NULL, (LPCWSTR)IDC_ARROW);
    wc.lpszClassName = L"AdrenalinaWindowClass";
    if (!RegisterClassExW(&wc) && GetLastError() != ERROR_CLASS_ALREADY_EXISTS) {
        ad_internal_logf(2, "WIN32", "RegisterClassExW failed: err=%lu", (unsigned long)GetLastError());
        return -1;
    }

    RECT rc = { 0, 0, g_width, g_height };
    AdjustWindowRectEx(&rc, WS_OVERLAPPEDWINDOW, FALSE, 0);
    int32_t win_w = rc.right - rc.left, win_h = rc.bottom - rc.top;
    int32_t pos_x = (GetSystemMetrics(SM_CXSCREEN) - win_w) / 2;
    int32_t pos_y = (GetSystemMetrics(SM_CYSCREEN) - win_h) / 2;
    g_hwnd = CreateWindowExW(0, L"AdrenalinaWindowClass", L"adrenalina - Aim Trainer",
                             WS_OVERLAPPEDWINDOW, pos_x < 0 ? 0 : pos_x, pos_y < 0 ? 0 : pos_y,
                             win_w, win_h, NULL, NULL, hinst, NULL);
    if (!g_hwnd) {
        ad_internal_logf(2, "WIN32", "CreateWindowExW failed: err=%lu", (unsigned long)GetLastError());
        ad_host_shutdown();
        return -2;
    }
    if (app_icon_big) SendMessageW(g_hwnd, WM_SETICON, ICON_BIG, (LPARAM)app_icon_big);
    if (app_icon_sm || app_icon_big) SendMessageW(g_hwnd, WM_SETICON, ICON_SMALL, (LPARAM)(app_icon_sm ? app_icon_sm : app_icon_big));

    RAWINPUTDEVICE rid = { 0x01, 0x02, 0, g_hwnd };
    if (!RegisterRawInputDevices(&rid, 1, sizeof(rid))) {
        g_input_errors++;
        ad_internal_logf(2, "INPUT", "RegisterRawInputDevices failed: err=%lu", (unsigned long)GetLastError());
    } else {
        ad_internal_logf(0, "INPUT", "Raw mouse registered (GetRawInputBuffer mode)");
    }

    if (ad_d3d_init(g_hwnd, g_width, g_height) != 0) {
        ad_internal_logf(2, "INIT", "D3D11 init failed");
        ad_host_shutdown();
        return -3;
    }
    ShowWindow(g_hwnd, SW_SHOW);
    UpdateWindow(g_hwnd);
    g_focused = (GetForegroundWindow() == g_hwnd) ? 1 : 0;
    g_running = 1; g_initialized = 1;
    g_last_frame_ns = g_last_perf_log_ns = ad_qpc_now_ns();
    ad_internal_logf(0, "INIT", "Host ready (%dx%d, focused=%d, tearing=%d, debug_layer=%d)",
                     g_width, g_height, g_focused, ad_d3d_tearing(), ad_d3d_debug_layer());
    return 0;
}

void ad_host_shutdown(void) {
    g_cursor_want_locked = 0; g_focused = 0; ad_apply_cursor_lock();
    ad_d3d_shutdown();
    if (g_hwnd) { DestroyWindow(g_hwnd); g_hwnd = NULL; }
    if (g_timer_period_set) { timeEndPeriod(1); g_timer_period_set = 0; }
    g_running = 0; g_initialized = 0;
    if (g_log_file) {
        ad_internal_logf(0, "INIT", "Host shutdown complete (frames=%llu, overflows=%u, d3d_err=%u, in_err=%u)",
                         (unsigned long long)g_frame_count, g_raw_overflows, ad_d3d_error_count(), g_input_errors);
        fflush(g_log_file); fclose(g_log_file); g_log_file = NULL;
    }
}

int32_t ad_host_poll(void) {
    ad_drain_raw_input_buffer();
    MSG msg;
    // Drain ALL messages including WM_INPUT so Windows IsHungAppWindow never triggers on Alt-Tab.
    for (int i = 0; i < 512 && PeekMessageW(&msg, NULL, 0, 0, PM_REMOVE); ++i) {
        if (msg.message == WM_QUIT) g_running = 0;
        TranslateMessage(&msg);
        DispatchMessageW(&msg);
    }
    ad_drain_raw_input_buffer();
    return g_running;
}

uint64_t ad_host_qpc_ns(void) { return ad_qpc_now_ns(); }
int32_t ad_host_width(void) { return g_width; }
int32_t ad_host_height(void) { return g_height; }
int32_t ad_host_is_focused(void) { return g_focused; }
int32_t ad_host_raw_overflows(void) { return (int32_t)g_raw_overflows; }
uint32_t ad_host_input_error_count(void) { return g_input_errors; }
uint32_t ad_host_gpu_error_count(void) { return ad_d3d_error_count(); }
int32_t ad_host_tearing_supported(void) { return ad_d3d_tearing(); }
HWND ad_internal_hwnd(void) { return g_hwnd; }
int32_t ad_internal_is_focused(void) { return g_focused; }
void ad_internal_reapply_cursor_lock(void) { ad_apply_cursor_lock(); }
uint64_t ad_internal_qpc_ns(void) { return ad_qpc_now_ns(); }

void ad_host_set_cursor_locked(int32_t locked) {
    int32_t want = locked ? 1 : 0;
    if (g_cursor_want_locked != want || (want && g_focused && !g_cursor_clipped)) {
        g_cursor_want_locked = want;
        ad_apply_cursor_lock();
    }
}

void ad_host_log(int32_t level, const uint8_t* ptr, uint64_t len) {
    if (!ptr || len == 0) return;
    char buf[1024];
    uint64_t n = len < 1023u ? len : 1023u;
    for (uint64_t i = 0; i < n; ++i) buf[i] = (ptr[i] == '\r' || ptr[i] == '\n') ? ' ' : (char)ptr[i];
    buf[n] = '\0';
    ad_internal_logf(level, "APP", "%s", buf);
}

int32_t ad_host_pop_raw_event(AdRawEvent* out) {
    if (!out || g_raw_tail == g_raw_head) return 0;
    *out = g_raw_ring[g_raw_tail];
    g_raw_tail = (g_raw_tail + 1u) & (AD_RAW_RING_CAP - 1u);
    return 1;
}

int32_t ad_host_pop_key_event(AdKeyEvent* out) {
    if (!out || g_key_tail == g_key_head) return 0;
    *out = g_key_ring[g_key_tail];
    g_key_tail = (g_key_tail + 1u) & (AD_KEY_RING_CAP - 1u);
    return 1;
}

int32_t ad_host_mouse_ui_state(int32_t* out_x, int32_t* out_y, uint32_t* out_down, uint32_t* out_pressed, int32_t* out_wheel) {
    if (out_x) *out_x = g_ui_x;
    if (out_y) *out_y = g_ui_y;
    if (out_down) *out_down = g_ui_down;
    if (out_pressed) *out_pressed = g_ui_pressed;
    if (out_wheel) *out_wheel = g_ui_wheel;
    g_ui_pressed = 0; g_ui_wheel = 0;
    return 1;
}

void ad_host_get_perf(AdPerfStats* out) {
    if (!out) return;
    uint64_t now_ns = ad_qpc_now_ns();
    float sum = 0.0f, p99 = 0.0f;
    if (g_ft_count > 0) {
        float tmp[AD_FT_CAP];
        for (uint32_t i = 0; i < g_ft_count; ++i) { tmp[i] = g_ft_samples[i]; sum += tmp[i]; }
        qsort(tmp, g_ft_count, sizeof(float), ad_cmp_float);
        p99 = tmp[(uint32_t)((float)(g_ft_count - 1u) * 0.99f)];
    }
    float avg = g_ft_count > 0 ? (sum / (float)g_ft_count) : 0.0f;
    *out = (AdPerfStats){
        avg > 0.0001f ? (1000.0f / avg) : 0.0f, avg, g_ft_max_ms, p99,
        ad_raw_rate_hz(now_ns), g_raw_overflows, ad_d3d_error_count(), g_input_errors,
        g_frame_count, ad_d3d_tearing(), ad_d3d_debug_layer(), g_last_vsync
    };
}

void ad_host_begin_frame(float br, float bg, float bb, float wr, float wg, float wb, float gr, float gg, float gb,
                         float yaw, float pitch, float vfov, float wd, float ww, float wh, int32_t gm) {
    ad_d3d_begin_frame(br, bg, bb, wr, wg, wb, gr, gg, gb, yaw, pitch, vfov, wd, ww, wh, gm);
}
void ad_host_draw_sphere(float x, float y, float z, float rad, float r, float g, float b, float flash) {
    ad_d3d_draw_sphere(x, y, z, rad, r, g, b, flash);
}
void ad_host_draw_rect(float x, float y, float w, float h, float r, float g, float b, float a) {
    ad_d3d_draw_rect(x, y, w, h, r, g, b, a);
}
void ad_host_draw_rect_border(float x, float y, float w, float h, float t, float r, float g, float b, float a) {
    ad_d3d_draw_rect_border(x, y, w, h, t, r, g, b, a);
}
void ad_host_draw_text(float x, float y, float s, float r, float g, float b, float a, const uint8_t* ptr, uint64_t len) {
    ad_d3d_draw_text(x, y, s, r, g, b, a, ptr, len);
}
void ad_host_draw_crosshair(int32_t st, float sz, float gap, float th, float r, float g, float b, float a, int32_t dot, int32_t ol) {
    ad_d3d_draw_crosshair(st, sz, gap, th, r, g, b, a, dot, ol);
}

int32_t ad_host_end_frame(int32_t vsync) {
    g_last_vsync = vsync ? 1 : 0;
    int32_t res = ad_d3d_end_frame(g_last_vsync);
    uint64_t now_ns = ad_qpc_now_ns();
    if (g_frame_count > 0 && now_ns > g_last_frame_ns) {
        float ft_ms = (float)(now_ns - g_last_frame_ns) / 1000000.0f;
        g_ft_samples[g_ft_idx] = ft_ms;
        g_ft_idx = (g_ft_idx + 1u) % AD_FT_CAP;
        if (g_ft_count < AD_FT_CAP) g_ft_count++;
        if (ft_ms > g_ft_max_ms) g_ft_max_ms = ft_ms;
    }
    g_last_frame_ns = now_ns; g_frame_count++;
    if ((now_ns - g_last_perf_log_ns) >= 5000000000ULL) {
        AdPerfStats st;
        ad_host_get_perf(&st);
        ad_internal_logf(3, "STATS",
            "FPS=%.1f ft_avg=%.2fms ft_p99=%.2fms ft_max=%.2fms raw_hz=%u overflows=%u d3d_err=%u in_err=%u",
            st.fps, st.frametime_ms, st.frametime_p99_ms, st.frametime_max_ms,
            st.raw_events_sec, st.raw_overflows, st.d3d_errors, st.input_errors);
        g_last_perf_log_ns = now_ns;
    }
    return res;
}

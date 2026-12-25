#pragma once
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef struct AdRawEvent {
    uint64_t t_ns;
    int32_t dx;
    int32_t dy;
    uint16_t btn_mask; // bit0=LMB down, bit1=RMB down, bit2=MMB down, bit8=LMB edge down, bit9=LMB edge up, bit10=RMB edge down, bit11=RMB edge up
    uint16_t flags;
} AdRawEvent;

typedef struct AdKeyEvent {
    uint32_t vk;
    uint32_t ch;
    uint8_t down;
    uint8_t repeat;
    uint16_t pad;
} AdKeyEvent;

typedef struct AdPerfStats {
    float fps;
    float frametime_ms;
    float frametime_max_ms;
    float frametime_p99_ms;
    uint32_t raw_events_sec;
    uint32_t raw_overflows;
    uint32_t d3d_errors;
    uint32_t input_errors;
    uint64_t frame_count;
    int32_t tearing;
    int32_t debug_layer;
    int32_t vsync;
} AdPerfStats;

// Lifecycle & logging
int32_t ad_host_init(int32_t width, int32_t height);
void ad_host_shutdown(void);
int32_t ad_host_poll(void); // returns 1 while running, 0 on WM_QUIT / close
uint64_t ad_host_qpc_ns(void);
int32_t ad_host_width(void);
int32_t ad_host_height(void);
int32_t ad_host_is_focused(void);
void ad_host_set_cursor_locked(int32_t locked);
int32_t ad_host_is_fullscreen(void);
void ad_host_set_fullscreen(int32_t fullscreen);
void ad_host_wait_frame_cap(int32_t fps_cap);
void ad_host_log(int32_t level, const uint8_t* ptr, uint64_t len); // 0=INFO, 1=WARN, 2=ERROR, 3=PERF

// Input queues (safe for 1k-8kHz via GetRawInputBuffer)
int32_t ad_host_pop_raw_event(AdRawEvent* out); // returns 1 if popped, 0 if empty
int32_t ad_host_pop_key_event(AdKeyEvent* out); // returns 1 if popped, 0 if empty
int32_t ad_host_mouse_ui_state(int32_t* out_x, int32_t* out_y, uint32_t* out_down, uint32_t* out_pressed, int32_t* out_wheel);
int32_t ad_host_raw_overflows(void);
uint32_t ad_host_input_error_count(void);
uint32_t ad_host_gpu_error_count(void);
int32_t ad_host_tearing_supported(void);
void ad_host_get_perf(AdPerfStats* out);

// Rendering (D3D11 + DXGI Flip-Model)
void ad_host_begin_frame(
    float bg_r, float bg_g, float bg_b,
    float wall_r, float wall_g, float wall_b,
    float grid_r, float grid_g, float grid_b,
    float cam_yaw_deg, float cam_pitch_deg, float vfov_deg,
    float wall_dist, float wall_w, float wall_h,
    int32_t grid_mode
);
void ad_host_draw_sphere(float x, float y, float z, float radius, float r, float g, float b, float flash);
void ad_host_draw_rect(float x, float y, float w, float h, float r, float g, float b, float a);
void ad_host_draw_rect_border(float x, float y, float w, float h, float thickness, float r, float g, float b, float a);
void ad_host_draw_text(float x, float y, float scale, float r, float g, float b, float a, const uint8_t* ptr, uint64_t len);
void ad_host_draw_crosshair(int32_t style, float size, float gap, float thickness, float r, float g, float b, float a, int32_t dot, int32_t outline);
int32_t ad_host_end_frame(int32_t vsync); // returns 0 ok, negative on fatal D3D error

// Internal hooks shared between win32_host.c and d3d11_render.c
void ad_internal_logf(int32_t level, const char* cat, const char* fmt, ...);
void ad_internal_record_d3d_err(const char* op, int32_t hr);
int32_t ad_d3d_init(void* hwnd, int32_t width, int32_t height);
void ad_d3d_resize(int32_t width, int32_t height);
void ad_d3d_shutdown(void);
int32_t ad_d3d_tearing(void);
int32_t ad_d3d_debug_layer(void);
uint32_t ad_d3d_error_count(void);
void ad_d3d_begin_frame(
    float bg_r, float bg_g, float bg_b,
    float wall_r, float wall_g, float wall_b,
    float grid_r, float grid_g, float grid_b,
    float cam_yaw_deg, float cam_pitch_deg, float vfov_deg,
    float wall_dist, float wall_w, float wall_h,
    int32_t grid_mode
);
void ad_d3d_draw_sphere(float x, float y, float z, float radius, float r, float g, float b, float flash);
void ad_d3d_draw_rect(float x, float y, float w, float h, float r, float g, float b, float a);
void ad_d3d_draw_rect_border(float x, float y, float w, float h, float thickness, float r, float g, float b, float a);
void ad_d3d_draw_text(float x, float y, float scale, float r, float g, float b, float a, const uint8_t* ptr, uint64_t len);
void ad_d3d_draw_crosshair(int32_t style, float size, float gap, float thickness, float r, float g, float b, float a, int32_t dot, int32_t outline);
int32_t ad_d3d_end_frame(int32_t vsync);

#ifdef __cplusplus
}
#endif

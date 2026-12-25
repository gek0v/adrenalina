#pragma once
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef struct AdTelemSample {
    uint64_t t_ns;
    int32_t dx;
    int32_t dy;
    float cam_yaw;
    float cam_pitch;
    float tgt_yaw;
    float tgt_pitch;
    uint32_t flags; // bit0=LMB down, bit1=shot/kill event, bit2=on_target, bit3=switch/reactive flip
} AdTelemSample;

typedef struct AdTelemSummary {
    int32_t scenario_idx;
    int32_t game_idx;
    float dpi;
    float sens;
    float cm_per_360;
    float vfov_deg;
    int32_t duration_s;
    int32_t score;
    int32_t hits;
    int32_t misses;
    float acc_or_tot_pct;
    float rmse_or_over_deg;
    float avg_ttk_ms;
    float kpm;
    int32_t difficulty;
} AdTelemSummary;

int32_t ad_telem_init(void);
void ad_telem_shutdown(void);
void ad_telem_reset(void);
void ad_telem_push(
    uint64_t t_ns, int32_t dx, int32_t dy,
    float cam_yaw, float cam_pitch,
    float tgt_yaw, float tgt_pitch,
    uint32_t flags
);
uint32_t ad_telem_count(void);
uint32_t ad_telem_overflows(void);
void ad_telem_set_meta(const uint8_t* map_ptr, uint64_t map_len, const uint8_t* score_ptr, uint64_t score_len);
int32_t ad_telem_flush_session(const AdTelemSummary* sum);
int32_t ad_telem_last_saved_id(void);

#ifdef __cplusplus
}
#endif

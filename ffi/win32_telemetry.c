#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "ad_host.h"
#include "ad_telemetry.h"

#define AD_TELEM_CAP 262144u
#define AD_TELEM_VERSION 1u
#define AD_TELEM_DIR_ROOT "data"
#define AD_TELEM_DIR_SESSIONS "data/sessions"
#define AD_TELEM_CSV_PATH "data/sessions/sessions.csv"

typedef struct AdRawHeader {
    char magic[4];
    uint32_t version;
    uint32_t count;
    uint32_t overflows;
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
    uint32_t reserved;
} AdRawHeader;

_Static_assert(sizeof(AdTelemSample) == 40, "AdTelemSample expected size is 40 bytes");
_Static_assert(sizeof(AdRawHeader) == 64, "AdRawHeader must be exactly 64 bytes");

static AdTelemSample* g_samples = NULL;
static uint32_t g_cap = 0;
static uint32_t g_count = 0;
static uint32_t g_overflows = 0;
static uint32_t g_seq = 0;
static int32_t g_last_saved_id = 0;
static char g_meta_map_id[48];
static char g_meta_scoring[24];

static void copy_csv_token(char* dst, size_t dst_cap, const uint8_t* ptr, uint64_t len) {
    if (!dst || dst_cap == 0) return;
    if (!ptr || len == 0) {
        dst[0] = '\0';
        return;
    }
    size_t max_n = dst_cap - 1u;
    size_t n = (len < (uint64_t)max_n) ? (size_t)len : max_n;
    for (size_t i = 0; i < n; i++) {
        char c = (char)ptr[i];
        if (c == ',' || c == '\r' || c == '\n' || c == ' ' || c == '\t') c = '_';
        dst[i] = c;
    }
    dst[n] = '\0';
}

void ad_telem_set_meta(const uint8_t* map_ptr, uint64_t map_len, const uint8_t* score_ptr, uint64_t score_len) {
    copy_csv_token(g_meta_map_id, sizeof(g_meta_map_id), map_ptr, map_len);
    copy_csv_token(g_meta_scoring, sizeof(g_meta_scoring), score_ptr, score_len);
}

static int32_t ensure_dir(const char* path) {
    if (CreateDirectoryA(path, NULL)) {
        return 0;
    }
    DWORD err = GetLastError();
    return (err == ERROR_ALREADY_EXISTS) ? 0 : -1;
}

int32_t ad_telem_init(void) {
    if (g_samples != NULL) {
        g_count = 0;
        g_overflows = 0;
        return 0;
    }
    size_t bytes = (size_t)AD_TELEM_CAP * sizeof(AdTelemSample);
    AdTelemSample* buf = (AdTelemSample*)malloc(bytes);
    if (!buf) {
        g_cap = 0;
        ad_internal_logf(2, "TELEM", "failed to allocate %zu bytes for telemetry ring", bytes);
        return -1;
    }
    g_samples = buf;
    g_cap = AD_TELEM_CAP;
    g_count = 0;
    g_overflows = 0;
    g_last_saved_id = 0;
    ad_internal_logf(0, "TELEM", "initialized cap=%u sample_size=%zu total_bytes=%zu",
                     g_cap, sizeof(AdTelemSample), bytes);
    return 0;
}

void ad_telem_shutdown(void) {
    if (g_samples != NULL) {
        free(g_samples);
        g_samples = NULL;
    }
    g_cap = 0;
    g_count = 0;
    g_overflows = 0;
}

void ad_telem_reset(void) {
    g_count = 0;
    g_overflows = 0;
}

void ad_telem_push(
    uint64_t t_ns, int32_t dx, int32_t dy,
    float cam_yaw, float cam_pitch,
    float tgt_yaw, float tgt_pitch,
    uint32_t flags
) {
    if (g_count < g_cap) {
        AdTelemSample s;
        s.t_ns = t_ns;
        s.dx = dx;
        s.dy = dy;
        s.cam_yaw = cam_yaw;
        s.cam_pitch = cam_pitch;
        s.tgt_yaw = tgt_yaw;
        s.tgt_pitch = tgt_pitch;
        s.flags = flags;
        g_samples[g_count++] = s;
    } else {
        g_overflows++;
    }
}

uint32_t ad_telem_count(void) {
    return g_count;
}

uint32_t ad_telem_overflows(void) {
    return g_overflows;
}

int32_t ad_telem_last_saved_id(void) {
    return g_last_saved_id;
}

static void make_unique_paths(
    const SYSTEMTIME* st,
    char* fname, size_t fname_cap,
    char* fpath, size_t fpath_cap
) {
    uint32_t base_seq = g_seq % 100u;
    for (uint32_t attempt = 0; attempt < 100u; attempt++) {
        uint32_t nn = (base_seq + attempt) % 100u;
        snprintf(fname, fname_cap, "run_%04u%02u%02u_%02u%02u%02u_%02u.adraw",
                 (unsigned)st->wYear, (unsigned)st->wMonth, (unsigned)st->wDay,
                 (unsigned)st->wHour, (unsigned)st->wMinute, (unsigned)st->wSecond,
                 (unsigned)nn);
        snprintf(fpath, fpath_cap, "%s/%s", AD_TELEM_DIR_SESSIONS, fname);
        if (GetFileAttributesA(fpath) == INVALID_FILE_ATTRIBUTES) {
            g_seq = (base_seq + attempt + 1u) % 100u;
            return;
        }
    }
    snprintf(fname, fname_cap, "run_%04u%02u%02u_%02u%02u%02u_%u.adraw",
             (unsigned)st->wYear, (unsigned)st->wMonth, (unsigned)st->wDay,
             (unsigned)st->wHour, (unsigned)st->wMinute, (unsigned)st->wSecond,
             (unsigned)g_seq);
    snprintf(fpath, fpath_cap, "%s/%s", AD_TELEM_DIR_SESSIONS, fname);
    g_seq++;
}

int32_t ad_telem_flush_session(const AdTelemSummary* sum) {
    if (!sum || !g_samples || g_count == 0) {
        return 0;
    }
    if (ensure_dir(AD_TELEM_DIR_ROOT) != 0 || ensure_dir(AD_TELEM_DIR_SESSIONS) != 0) {
        ad_internal_logf(2, "TELEM", "failed to create %s directory", AD_TELEM_DIR_SESSIONS);
        return -1;
    }

    SYSTEMTIME st;
    GetLocalTime(&st);

    char fname[64];
    char fpath[128];
    make_unique_paths(&st, fname, sizeof(fname), fpath, sizeof(fpath));

    AdRawHeader hdr;
    memset(&hdr, 0, sizeof(hdr));
    hdr.magic[0] = 'A';
    hdr.magic[1] = 'D';
    hdr.magic[2] = 'R';
    hdr.magic[3] = '1';
    hdr.version = AD_TELEM_VERSION;
    hdr.count = g_count;
    hdr.overflows = g_overflows;
    hdr.scenario_idx = sum->scenario_idx;
    hdr.game_idx = sum->game_idx;
    hdr.dpi = sum->dpi;
    hdr.sens = sum->sens;
    hdr.cm_per_360 = sum->cm_per_360;
    hdr.vfov_deg = sum->vfov_deg;
    hdr.duration_s = sum->duration_s;
    hdr.score = sum->score;
    hdr.hits = sum->hits;
    hdr.misses = sum->misses;
    hdr.acc_or_tot_pct = sum->acc_or_tot_pct;
    hdr.reserved = ((uint32_t)(sum->difficulty & 0xFF)) | (0xD1u << 8);

    FILE* rf = NULL;
    if (fopen_s(&rf, fpath, "wb") != 0 || !rf) {
        ad_internal_logf(2, "TELEM", "failed to open %s for write", fpath);
        return -2;
    }
    if (fwrite(&hdr, sizeof(hdr), 1, rf) != 1 ||
        fwrite(g_samples, sizeof(AdTelemSample), (size_t)g_count, rf) != (size_t)g_count) {
        fclose(rf);
        ad_internal_logf(2, "TELEM", "failed to write %u samples to %s", g_count, fpath);
        return -3;
    }
    if (fclose(rf) != 0) {
        ad_internal_logf(2, "TELEM", "failed to close %s", fpath);
        return -4;
    }

    FILE* cf = NULL;
    if (fopen_s(&cf, AD_TELEM_CSV_PATH, "ab") != 0 || !cf) {
        ad_internal_logf(2, "TELEM", "failed to open %s for append", AD_TELEM_CSV_PATH);
        return -5;
    }
    int need_header = 0;
    if (fseek(cf, 0, SEEK_END) == 0 && ftell(cf) == 0) {
        need_header = 1;
    }
    if (need_header) {
        if (fputs("timestamp,file,scenario_idx,game_idx,dpi,sens,cm360,vfov,duration_s,"
                  "score,hits,misses,acc_or_tot,rmse_or_over,avg_ttk_ms,kpm,samples,overflows,difficulty,map_id,scoring\n", cf) < 0) {
            fclose(cf);
            ad_internal_logf(2, "TELEM", "failed to write header to %s", AD_TELEM_CSV_PATH);
            return -6;
        }
    }
    char ts[32];
    snprintf(ts, sizeof(ts), "%04u-%02u-%02u %02u:%02u:%02u",
             (unsigned)st.wYear, (unsigned)st.wMonth, (unsigned)st.wDay,
             (unsigned)st.wHour, (unsigned)st.wMinute, (unsigned)st.wSecond);
    int written = fprintf(
        cf,
        "%s,%s,%d,%d,%.1f,%.4f,%.3f,%.2f,%d,%d,%d,%d,%.2f,%.3f,%.2f,%.2f,%u,%u,%d,%s,%s\n",
        ts, fname,
        (int)sum->scenario_idx, (int)sum->game_idx,
        (double)sum->dpi, (double)sum->sens, (double)sum->cm_per_360, (double)sum->vfov_deg,
        (int)sum->duration_s, (int)sum->score, (int)sum->hits, (int)sum->misses,
        (double)sum->acc_or_tot_pct, (double)sum->rmse_or_over_deg,
        (double)sum->avg_ttk_ms, (double)sum->kpm,
        (unsigned)g_count, (unsigned)g_overflows, (int)sum->difficulty,
        g_meta_map_id, g_meta_scoring
    );
    g_meta_map_id[0] = '\0';
    g_meta_scoring[0] = '\0';
    if (written < 0 || fclose(cf) != 0) {
        ad_internal_logf(2, "TELEM", "failed to append summary row to %s", AD_TELEM_CSV_PATH);
        return -6;
    }

    uint32_t saved_count = g_count;
    uint32_t saved_ovf = g_overflows;
    g_last_saved_id++;
    g_count = 0;
    g_overflows = 0;
    ad_internal_logf(0, "TELEM", "saved id=%d file=%s samples=%u overflows=%u",
                     g_last_saved_id, fname, saved_count, saved_ovf);
    return 1;
}

#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>
#include <mmsystem.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "ad_audio.h"

// Procedural ambient dark-electronic loop (120 BPM, 8 bars = 16.0 s, 22050 Hz mono 16-bit PCM).
// Uses a single hardware-looped WAVEHDR (WHDR_BEGINLOOP | WHDR_ENDLOOP) for 0% CPU overhead.
#define AD_MUSIC_SR      22050u
#define AD_MUSIC_SEC     16u
#define AD_MUSIC_SAMPLES (AD_MUSIC_SR * AD_MUSIC_SEC)
#define AD_MUSIC_PI      3.14159265358979323846f
#define AD_MUSIC_TWO_PI  (2.0f * AD_MUSIC_PI)

static HWAVEOUT g_music_wave = NULL;
static WAVEHDR g_music_hdr;
static int32_t g_music_prepared = 0;
static int32_t g_music_initialized = 0;
static int32_t g_music_synth_done = 0;
static int32_t g_music_errors = 0;
static float g_music_volume = 0.25f;
static int16_t* g_music_dry = NULL;
static int16_t* g_music_out = NULL;

static float mclamp(float v, float lo, float hi) {
    if (!(v == v)) return lo;
    return (v < lo) ? lo : (v > hi) ? hi : v;
}

static uint32_t xorshift32(uint32_t* st) {
    uint32_t x = *st;
    x ^= x << 13;
    x ^= x >> 17;
    x ^= x << 5;
    *st = x;
    return x;
}

static void record_music_err(const char* op, MMRESULT mr) {
    char msg[128];
    if (waveOutGetErrorTextA(mr, msg, (UINT)sizeof(msg)) != MMSYSERR_NOERROR) msg[0] = '\0';
    g_music_errors++;
    fprintf(stderr, "[ad_music] %s failed (MMRESULT=%u) %s\n", op, (unsigned)mr, msg);
}

static int32_t synthesize_ambient_loop(void) {
    if (g_music_synth_done) return 0;
    g_music_dry = (int16_t*)malloc(AD_MUSIC_SAMPLES * sizeof(int16_t));
    g_music_out = (int16_t*)malloc(AD_MUSIC_SAMPLES * sizeof(int16_t));
    float* mix = (float*)calloc(AD_MUSIC_SAMPLES, sizeof(float));
    if (!g_music_dry || !g_music_out || !mix) {
        free(mix);
        return -1;
    }

    // 4 chords x 4 seconds each: Am -> F -> C -> G (calm flow-state minor synth loop).
    static const float roots[4]   = { 55.00f, 43.65f, 65.41f, 49.00f }; // A1, F1, C2, G1
    static const float arp[4][4]  = {
        { 220.00f, 261.63f, 329.63f, 261.63f }, // Am
        { 174.61f, 220.00f, 261.63f, 220.00f }, // F
        { 261.63f, 329.63f, 392.00f, 329.63f }, // C
        { 196.00f, 246.94f, 293.66f, 246.94f }  // G
    };

    const float sr = (float)AD_MUSIC_SR;
    const float beat_s = 0.5f;   // 120 BPM
    const float eighth_s = 0.25f;
    uint32_t rng = 0x13579BDFu;
    float lp_pad = 0.0f;
    float lp_hat = 0.0f;
    float bass_phase = 0.0f;
    float pad_phase1 = 0.0f;
    float pad_phase2 = 0.0f;
    float kick_phase = 0.0f;
    uint32_t last_beat = 0xFFFFFFFFu;
    uint32_t last_eighth = 0xFFFFFFFFu;
    float arp_phase = 0.0f;
    float arp_freq = arp[0][0];

    for (uint32_t i = 0; i < AD_MUSIC_SAMPLES; ++i) {
        float t = (float)i / sr;
        int chord = ((int)(t / 4.0f)) & 3;
        float ct = t - (float)chord * 4.0f;

        // 1) Soft muted four-on-the-floor pulse kick (gentle low thump, non-intrusive).
        uint32_t beat_idx = (uint32_t)(t / beat_s);
        float bt = t - (float)beat_idx * beat_s;
        if (beat_idx != last_beat) { kick_phase = 0.0f; last_beat = beat_idx; }
        float kfreq = 102.0f * expf(-bt / 0.042f) + 46.0f;
        kick_phase += (AD_MUSIC_TWO_PI * kfreq) / sr;
        float kenv = expf(-bt / 0.11f) * (bt < 0.004f ? bt / 0.004f : 1.0f);
        float kick = 0.42f * sinf(kick_phase) * kenv;

        // 2) Warm sidechained sub-bass drone (ducks subtly on each kick).
        float duck = 0.42f + 0.58f * (1.0f - expf(-bt / 0.12f));
        float bfreq = roots[chord];
        bass_phase += (AD_MUSIC_TWO_PI * bfreq) / sr;
        float bass = 0.28f * (sinf(bass_phase) + 0.18f * sinf(2.0f * bass_phase)) * duck;

        // 3) Filtered ambient detuned pad (smooth low-pass).
        float pf = roots[chord] * 2.0f;
        pad_phase1 += (AD_MUSIC_TWO_PI * (pf * 0.996f)) / sr;
        pad_phase2 += (AD_MUSIC_TWO_PI * (pf * 1.501f)) / sr;
        float raw_pad = 0.55f * sinf(pad_phase1) + 0.35f * sinf(pad_phase2) + 0.18f * sinf(2.0f * pad_phase1);
        float c_env = (ct < 0.35f ? ct / 0.35f : 1.0f) * (ct > 3.65f ? (4.0f - ct) / 0.35f : 1.0f);
        lp_pad += 0.035f * (raw_pad - lp_pad);
        float pad = 0.26f * lp_pad * (0.65f + 0.35f * c_env) * duck;

        // 4) Soft plucked 8th-note synth arpeggio (gentle focus pulse).
        uint32_t eighth_idx = (uint32_t)(t / eighth_s);
        float et = t - (float)eighth_idx * eighth_s;
        if (eighth_idx != last_eighth) {
            arp_freq = arp[chord][eighth_idx & 3u];
            last_eighth = eighth_idx;
        }
        arp_phase += (AD_MUSIC_TWO_PI * arp_freq) / sr;
        float aenv = expf(-et / 0.095f) * (et < 0.005f ? et / 0.005f : 1.0f);
        float pluck = 0.20f * (sinf(arp_phase) + 0.25f * sinf(2.0f * arp_phase)) * aenv;

        // 5) Very soft off-beat filtered hat shimmer.
        float ot = fmodf(t + 0.25f, beat_s);
        float n = ((float)(xorshift32(&rng) & 0xFFFFu) / 32768.0f) - 1.0f;
        float hp = n - lp_hat;
        lp_hat += 0.30f * (n - lp_hat);
        float henv = expf(-ot / 0.022f) * (ot < 0.002f ? ot / 0.002f : 1.0f);
        float hat = 0.055f * hp * henv;

        mix[i] = kick + bass + pad + pluck + hat;
    }

    // Subtle baked feedback delay (375 ms dotted-8th echo) on the mix for spacious vibe.
    const uint32_t delay_samp = (AD_MUSIC_SR * 3u) / 8u;
    for (uint32_t i = delay_samp; i < AD_MUSIC_SAMPLES; ++i) {
        mix[i] += 0.18f * mix[i - delay_samp];
    }

    // Seamless crossfade edge (25 ms) + normalize to relaxed background headroom (peak 0.55).
    const uint32_t fade_n = (AD_MUSIC_SR * 25u) / 1000u;
    for (uint32_t i = 0; i < fade_n; ++i) {
        float g = (float)i / (float)fade_n;
        mix[i] *= g;
        mix[AD_MUSIC_SAMPLES - 1u - i] *= g;
    }
    float peak = 0.0f;
    for (uint32_t i = 0; i < AD_MUSIC_SAMPLES; ++i) {
        float a = fabsf(mix[i]);
        if (a > peak) peak = a;
    }
    float gain = (peak > 1e-6f) ? (0.55f / peak) : 0.0f;
    for (uint32_t i = 0; i < AD_MUSIC_SAMPLES; ++i) {
        float s = mclamp(mix[i] * gain, -1.0f, 1.0f);
        g_music_dry[i] = (int16_t)(s * 32767.0f);
    }
    free(mix);
    g_music_synth_done = 1;
    return 0;
}

static void stop_music_playback(void) {
    if (g_music_wave && g_music_prepared) {
        waveOutReset(g_music_wave);
        waveOutUnprepareHeader(g_music_wave, &g_music_hdr, sizeof(WAVEHDR));
        g_music_prepared = 0;
    }
}

static void apply_music_playback(void) {
    if (!g_music_initialized || !g_music_wave || !g_music_dry || !g_music_out) return;
    stop_music_playback();
    if (g_music_volume <= 0.0001f) return;

    int32_t vol_q15 = (int32_t)(g_music_volume * 32768.0f + 0.5f);
    if (vol_q15 > 32768) vol_q15 = 32768;
    for (uint32_t i = 0; i < AD_MUSIC_SAMPLES; ++i) {
        int32_t v = ((int32_t)g_music_dry[i] * vol_q15) >> 15;
        g_music_out[i] = (int16_t)(v > 32767 ? 32767 : (v < -32768 ? -32768 : v));
    }

    memset(&g_music_hdr, 0, sizeof(WAVEHDR));
    g_music_hdr.lpData = (LPSTR)g_music_out;
    g_music_hdr.dwBufferLength = (DWORD)(AD_MUSIC_SAMPLES * sizeof(int16_t));
    g_music_hdr.dwFlags = WHDR_BEGINLOOP | WHDR_ENDLOOP;
    g_music_hdr.dwLoops = 0xFFFFFFFFu;
    MMRESULT mr = waveOutPrepareHeader(g_music_wave, &g_music_hdr, sizeof(WAVEHDR));
    if (mr != MMSYSERR_NOERROR) { record_music_err("waveOutPrepareHeader", mr); return; }
    g_music_prepared = 1;
    mr = waveOutWrite(g_music_wave, &g_music_hdr, sizeof(WAVEHDR));
    if (mr != MMSYSERR_NOERROR) record_music_err("waveOutWrite", mr);
}

int32_t ad_music_init(void) {
    if (g_music_initialized) return 0;
    if (synthesize_ambient_loop() != 0) {
        g_music_errors++;
        return -1;
    }
    WAVEFORMATEX wfx;
    memset(&wfx, 0, sizeof(wfx));
    wfx.wFormatTag = WAVE_FORMAT_PCM;
    wfx.nChannels = 1;
    wfx.nSamplesPerSec = AD_MUSIC_SR;
    wfx.wBitsPerSample = 16;
    wfx.nBlockAlign = 2;
    wfx.nAvgBytesPerSec = AD_MUSIC_SR * 2u;
    MMRESULT mr = waveOutOpen(&g_music_wave, WAVE_MAPPER, &wfx, 0, 0, CALLBACK_NULL);
    if (mr != MMSYSERR_NOERROR) {
        g_music_wave = NULL;
        record_music_err("waveOutOpen", mr);
        return -1;
    }
    g_music_initialized = 1;
    apply_music_playback();
    return 0;
}

void ad_music_shutdown(void) {
    stop_music_playback();
    if (g_music_wave) {
        waveOutClose(g_music_wave);
        g_music_wave = NULL;
    }
    g_music_initialized = 0;
}

void ad_music_set_volume(float vol) {
    float clamped = mclamp(vol, 0.0f, 1.0f);
    if (fabsf(clamped - g_music_volume) < 0.001f && g_music_prepared == (clamped > 0.0001f)) {
        return;
    }
    g_music_volume = clamped;
    apply_music_playback();
}

float ad_music_get_volume(void) { return g_music_volume; }
int32_t ad_music_error_count(void) { return g_music_errors; }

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

// Evolving 32-bar Hyperpop / Glitch-Electropop track (~51s @ 150 BPM, 22050 Hz mono PCM).
// 4 distinct 8-bar sections (Intro/Build -> Drop -> Harmonic Bridge -> Super-Drop) with
// automated filter sweeps, 3 chord progressions, varied drum grooves, portamento lead,
// and glitch fills. Single hardware-looped WAVEHDR keeps runtime CPU overhead at 0%.
#define AD_MUSIC_SR      22050u
#define AD_MUSIC_BARS    32u
#define AD_MUSIC_PI      3.14159265358979323846f
#define AD_MUSIC_TWO_PI  (2.0f * AD_MUSIC_PI)

static HWAVEOUT g_music_wave = NULL;
static WAVEHDR g_music_hdr;
static int32_t g_music_prepared = 0, g_music_initialized = 0;
static int32_t g_music_synth_done = 0, g_music_errors = 0;
static int32_t g_music_bpm = 150;
static uint32_t g_music_samples = 0;
static float g_music_volume = 0.25f;
static int16_t* g_music_dry = NULL;
static int16_t* g_music_out = NULL;

static int32_t snap_music_bpm(int32_t bpm) {
    if (bpm <= 135) return 120;
    if (bpm <= 157) return 150;
    if (bpm <= 172) return 165;
    if (bpm <= 190) return 180;
    return 200;
}

static float mclamp(float v, float lo, float hi) {
    if (!(v == v)) return lo;
    return (v < lo) ? lo : (v > hi) ? hi : v;
}

static float noise_bipolar(uint32_t* st) {
    uint32_t x = *st;
    x ^= x << 13; x ^= x >> 17; x ^= x << 5;
    *st = x;
    return ((float)(x & 0xFFFFu) / 32768.0f) - 1.0f;
}

static float bright_lead_osc(float phase, float freq) {
    float y = sinf(phase);
    if (freq * 2.0f < 8200.0f) y += 0.48f * sinf(2.0f * phase);
    if (freq * 3.0f < 8200.0f) y += 0.34f * sinf(3.0f * phase);
    if (freq * 4.0f < 8200.0f) y += 0.20f * sinf(4.0f * phase);
    if (freq * 5.0f < 8200.0f) y += 0.12f * sinf(5.0f * phase);
    return y * 0.56f;
}

static float saw_pad_osc(float phase, float freq) {
    float y = sinf(phase);
    if (freq * 2.0f < 5200.0f) y += 0.42f * sinf(2.0f * phase);
    if (freq * 3.0f < 5200.0f) y += 0.24f * sinf(3.0f * phase);
    return y * 0.62f;
}

static void record_music_err(const char* op, MMRESULT mr) {
    char msg[128];
    if (waveOutGetErrorTextA(mr, msg, (UINT)sizeof(msg)) != MMSYSERR_NOERROR) msg[0] = '\0';
    g_music_errors++;
    fprintf(stderr, "[ad_music] %s failed (MMRESULT=%u) %s\n", op, (unsigned)mr, msg);
}

// 12-chord palette in F# minor / A major family (Hz).
// 0:F#m, 1:D, 2:A, 3:E, 4:C#m, 5:Bm, 6:E7, 7:C#7
static const float k_bass_root[8] = {
    92.50f, 73.42f, 55.00f, 82.41f, 69.30f, 61.74f, 82.41f, 69.30f
};
static const float k_chords[8][3] = {
    { 185.00f, 220.00f, 277.18f }, // F#m
    { 146.83f, 185.00f, 220.00f }, // D
    { 164.81f, 220.00f, 277.18f }, // A
    { 164.81f, 207.65f, 246.94f }, // E
    { 138.59f, 164.81f, 207.65f }, // C#m
    { 123.47f, 146.83f, 185.00f }, // Bm
    { 146.83f, 207.65f, 246.94f }, // E7
    { 138.59f, 174.61f, 246.94f }  // C#7
};

// 4-section chord map (32 bars total).
static const uint8_t k_bar_chord[AD_MUSIC_BARS] = {
    // Sec A: Intro/Build (F#m D A E x2)
    0, 1, 2, 3,  0, 1, 2, 3,
    // Sec B: Main Hyperpop Drop (F#m D A E, F#m D A E7)
    0, 1, 2, 3,  0, 1, 2, 6,
    // Sec C: Harmonic Bridge (D E C#m F#m, D E A E)
    1, 3, 4, 0,  1, 3, 2, 3,
    // Sec D: Super-Drop (Bm D A E, F#m D A C#7)
    5, 1, 2, 3,  0, 1, 2, 7
};

// Scale tones (A major / F# minor) for melodic phrasing (octave 4..6).
static const float k_arp_a[4][16] = {
    { 369.99f, 554.37f, 659.25f, 440.00f, 369.99f, 440.00f, 554.37f, 739.99f,
      659.25f, 554.37f, 440.00f, 554.37f, 659.25f, 554.37f, 880.00f, 659.25f },
    { 293.66f, 440.00f, 587.33f, 369.99f, 440.00f, 554.37f, 587.33f, 739.99f,
      659.25f, 587.33f, 440.00f, 739.99f, 587.33f, 440.00f, 739.99f, 659.25f },
    { 440.00f, 659.25f, 880.00f, 554.37f, 493.88f, 554.37f, 659.25f, 880.00f,
      659.25f, 554.37f, 493.88f, 659.25f, 880.00f, 659.25f, 554.37f, 493.88f },
    { 329.63f, 493.88f, 659.25f, 415.30f, 493.88f, 659.25f, 830.61f, 987.77f,
      830.61f, 659.25f, 493.88f, 830.61f, 739.99f, 659.25f, 493.88f, 830.61f }
};

// Catchy topline hooks (0 = rest/hold) for Drop (B), Bridge (C), and Super-Drop (D).
static const float k_hook_b[8][8] = {
    { 739.99f, 0.0f,    659.25f, 554.37f, 659.25f, 0.0f,    440.00f, 554.37f },
    { 587.33f, 0.0f,    739.99f, 0.0f,    880.00f, 739.99f, 659.25f, 0.0f    },
    { 880.00f, 830.61f, 659.25f, 0.0f,    554.37f, 659.25f, 739.99f, 0.0f    },
    { 659.25f, 0.0f,    493.88f, 554.37f, 659.25f, 830.61f, 987.77f, 830.61f },
    { 880.00f, 0.0f,    739.99f, 659.25f, 739.99f, 880.00f, 1108.7f, 880.00f },
    { 987.77f, 0.0f,    880.00f, 739.99f, 587.33f, 0.0f,    739.99f, 880.00f },
    { 1108.7f, 987.77f, 880.00f, 659.25f, 880.00f, 0.0f,    659.25f, 739.99f },
    { 830.61f, 0.0f,    987.77f, 1108.7f, 987.77f, 830.61f, 739.99f, 659.25f }
};

static const float k_hook_c[8][8] = {
    { 587.33f, 0.0f, 0.0f, 659.25f, 739.99f, 0.0f, 0.0f, 587.33f },
    { 659.25f, 0.0f, 0.0f, 739.99f, 830.61f, 0.0f, 659.25f, 0.0f },
    { 554.37f, 0.0f, 659.25f, 0.0f, 830.61f, 0.0f, 739.99f, 0.0f },
    { 739.99f, 0.0f, 0.0f, 659.25f, 554.37f, 0.0f, 440.00f, 0.0f },
    { 587.33f, 659.25f, 739.99f, 0.0f, 880.00f, 0.0f, 739.99f, 0.0f },
    { 830.61f, 0.0f, 739.99f, 830.61f, 987.77f, 0.0f, 830.61f, 0.0f },
    { 880.00f, 0.0f, 1108.7f, 0.0f, 987.77f, 880.00f, 739.99f, 659.25f },
    { 659.25f, 739.99f, 830.61f, 987.77f, 1108.7f, 987.77f, 830.61f, 739.99f }
};

static const float k_hook_d[8][8] = {
    { 987.77f, 880.00f, 739.99f, 0.0f, 587.33f, 739.99f, 987.77f, 0.0f },
    { 1108.7f, 0.0f, 987.77f, 880.00f, 739.99f, 880.00f, 987.77f, 1108.7f },
    { 880.00f, 0.0f, 659.25f, 880.00f, 1108.7f, 0.0f, 880.00f, 659.25f },
    { 830.61f, 987.77f, 830.61f, 659.25f, 493.88f, 659.25f, 830.61f, 0.0f },
    { 739.99f, 880.00f, 1108.7f, 880.00f, 739.99f, 659.25f, 554.37f, 659.25f },
    { 587.33f, 739.99f, 880.00f, 739.99f, 987.77f, 0.0f, 880.00f, 739.99f },
    { 1108.7f, 1108.7f, 987.77f, 880.00f, 830.61f, 880.00f, 987.77f, 1108.7f },
    { 1108.7f, 987.77f, 830.61f, 739.99f, 659.25f, 554.37f, 493.88f, 440.00f }
};

static int should_kick(uint32_t sec, uint32_t bar_in_sec, uint32_t step) {
    if (sec == 0) {
        if (bar_in_sec < 4u) return (step == 0u || step == 8u);
        if (bar_in_sec == 7u && step >= 12u) return 0; // pre-drop breath
        return ((step & 3u) == 0u) || ((bar_in_sec & 1u) == 1u && step == 14u);
    }
    if (sec == 2) { // Half-time bridge then 4-on-floor build
        if (bar_in_sec < 4u) return (step == 0u || step == 6u || step == 10u);
        return ((step & 3u) == 0u);
    }
    // Drops B & D: punchy hyperpop bounce with syncopated pickups
    if (bar_in_sec == 7u && step == 15u) return 0;
    if ((step & 3u) == 0u) return 1;
    if ((bar_in_sec & 1u) == 1u && step == 14u) return 1;
    if (sec == 3 && (bar_in_sec == 2u || bar_in_sec == 6u) && step == 10u) return 1;
    return 0;
}

static int should_snare(uint32_t sec, uint32_t bar_in_sec, uint32_t step) {
    if (sec == 0) {
        if (bar_in_sec < 3u) return 0;
        if (bar_in_sec == 3u) return (step == 12u || step == 14u);
        if (bar_in_sec == 7u) return (step == 4u || step == 10u || step >= 12u);
        return (step == 4u || step == 12u);
    }
    if (sec == 2) {
        if (bar_in_sec < 4u) return (step == 8u);
        if (bar_in_sec == 6u) return (step == 4u || step == 8u || step == 12u || step == 14u);
        if (bar_in_sec == 7u) return (step >= 8u); // build roll into Super-Drop
        return (step == 4u || step == 12u);
    }
    int turn = (bar_in_sec == 3u || bar_in_sec == 7u);
    return (step == 4u || step == 12u || (turn && step == 15u));
}

static int32_t synthesize_hyperpop_loop(void) {
    if (g_music_synth_done) return 0;
    uint32_t bpm = (uint32_t)g_music_bpm;
    uint32_t six_n = (AD_MUSIC_SR * 15u) / bpm;
    uint32_t beat_n = six_n * 4u;
    uint32_t bar_n = beat_n * 4u;
    uint32_t total_n = bar_n * AD_MUSIC_BARS;
    float half_beat_s = ((float)beat_n / (float)AD_MUSIC_SR) * 0.5f;
    float tempo_scale = 150.0f / (float)bpm;
    free(g_music_dry); free(g_music_out);
    g_music_dry = (int16_t*)malloc(total_n * sizeof(int16_t));
    g_music_out = (int16_t*)malloc(total_n * sizeof(int16_t));
    float* mix = (float*)calloc(total_n, sizeof(float));
    float* dly = (float*)calloc(total_n, sizeof(float));
    if (!g_music_dry || !g_music_out || !mix || !dly) {
        free(mix); free(dly);
        return -1;
    }
    g_music_samples = total_n;

    const float sr = (float)AD_MUSIC_SR;
    uint32_t rng = 0x5A17C3E9u;
    float kick_phase = 0.0f, snare_phase = 0.0f, bass_phase = 0.0f;
    float stab_p[3] = { 0.0f, 0.0f, 0.0f };
    float arp_p = 0.0f, lead_p1 = 0.0f, lead_p2 = 0.0f;
    float lp_bass = 0.0f, lp_stab = 0.0f, lp_arp = 0.0f, lp_lead = 0.0f;
    float sn_lp = 0.0f, sn_bp = 0.0f, hat_lp = 0.0f, hat_hp_st = 0.0f;
    uint32_t kick_age = bar_n, snare_age = bar_n, hat_age = bar_n;
    uint32_t last_step = 0xFFFFFFFFu, last_sub = 0xFFFFFFFFu;
    float kick_amp = 1.0f, snare_amp = 1.0f, hat_amp = 0.0f, hat_decay = 0.018f * tempo_scale;
    float arp_freq = k_arp_a[0][0], arp_t = 0.0f;
    float lead_freq = 440.0f, lead_target = 440.0f, lead_t = 10.0f, lead_dur = 0.18f;
    float lead_active = 0.0f;

    for (uint32_t i = 0; i < total_n; ++i) {
        uint32_t bar = i / bar_n, bar_pos = i % bar_n;
        uint32_t sec = bar >> 3u, bar_in_sec = bar & 7u;
        uint32_t chord_id = k_bar_chord[bar];
        uint32_t step = bar_pos / six_n;
        uint32_t half_step = ((bar_pos % six_n) >= (six_n / 2u)) ? 1u : 0u;
        uint32_t g_step = bar * 16u + step, g_sub = g_step * 2u + half_step;
        float bar_prog = (float)bar_pos / (float)bar_n;
        float sec_prog = ((float)bar_in_sec + bar_prog) / 8.0f;
        int is_turn = (bar_in_sec == 3u || bar_in_sec == 7u);

        if (g_step != last_step) {
            last_step = g_step;
            if (should_kick(sec, bar_in_sec, step)) {
                kick_phase = 0.0f; kick_age = 0u;
                kick_amp = ((step & 3u) == 0u) ? 1.0f : 0.84f;
                if (sec == 0 && bar_in_sec < 4u) kick_amp *= 0.82f;
            }
            if (should_snare(sec, bar_in_sec, step)) {
                snare_phase = 0.0f; snare_age = 0u;
                snare_amp = (sec == 2 && bar_in_sec == 7u) ? (0.45f + 0.55f * (float)(step - 7u) / 9.0f) : 1.0f;
                if (sec == 0 && bar_in_sec == 7u && step >= 12u) {
                    snare_amp = 0.55f + 0.12f * (float)(step - 12u);
                }
            }
            int play_hat = (sec == 2 && bar_in_sec < 4u) ? ((step & 3u) == 2u)
                         : ((step & 1u) == 1u || (step & 3u) == 2u || (sec == 3 && (step & 3u) == 0u));
            if (play_hat) {
                hat_age = 0u;
                int open_h = ((step & 3u) == 2u);
                hat_amp = open_h ? (sec == 3 ? 1.08f : 0.92f) : (((step & 3u) == 3u) ? 0.54f : 0.36f);
                hat_decay = (open_h ? 0.036f : 0.015f) * tempo_scale;
            }
            // Varied sparkle arp bank mapped from chord + section octave lift
            uint32_t arp_bank = (chord_id & 3u);
            uint32_t arp_idx = (sec == 2) ? (15u - step) : ((sec == 3 && (bar_in_sec & 1u)) ? ((step * 3u) & 15u) : step);
            float af = k_arp_a[arp_bank][arp_idx];
            if ((sec == 1 || sec == 3) && bar_in_sec >= 4u && af < 580.0f) af *= 2.0f;
            if (sec == 0 && bar_in_sec < 4u) af *= 0.5f;
            arp_freq = af; arp_t = 0.0f;

            // Topline hook melody on 8th-note grid (sections B, C, D)
            if (sec >= 1u && (step & 1u) == 0u) {
                uint32_t h_idx = step >> 1u;
                float hf = (sec == 1u) ? k_hook_b[bar_in_sec][h_idx]
                         : (sec == 2u) ? k_hook_c[bar_in_sec][h_idx]
                         : k_hook_d[bar_in_sec][h_idx];
                if (hf > 0.0f) {
                    lead_target = hf;
                    if (lead_active < 0.05f) lead_freq = hf;
                    lead_t = 0.0f;
                    lead_dur = ((sec == 2u) ? 0.36f : 0.16f) * tempo_scale;
                    lead_active = 1.0f;
                }
            }
        }
        if (g_sub != last_sub) {
            last_sub = g_sub;
            if (is_turn && step >= 12u && half_step == 1u && sec != 2u) {
                hat_age = 0u; hat_decay = 0.012f * tempo_scale;
                hat_amp = 0.52f + 0.10f * (float)(step - 12u); // 32nd glitch roll
            }
            if ((sec == 1u || sec == 3u) && bar_in_sec == 7u && step >= 13u) {
                arp_freq = (step == 15u) ? 1108.7f : 880.0f; arp_t = 0.0f;
                if (step == 15u && half_step == 1u) { snare_phase = 0.0f; snare_age = 0u; snare_amp = 0.9f; }
            }
        }

        // Dynamic filter automation per section so energy rises and breathes
        float lp_cut_arp = (sec == 0u) ? (0.16f + 0.42f * sec_prog)
                         : (sec == 2u) ? (0.24f + 0.34f * sec_prog)
                         : (0.50f + 0.14f * sinf(sec_prog * AD_MUSIC_PI));
        float lp_cut_stab = (sec == 0u) ? (0.09f + 0.14f * sec_prog)
                          : (sec == 2u) ? (0.18f + 0.12f * sec_prog)
                          : 0.16f;

        // 1) Kick
        float kt = (float)kick_age / sr;
        kick_phase += (AD_MUSIC_TWO_PI * (48.0f + 165.0f * expf(-kt / 0.021f))) / sr;
        float kenv = expf(-kt / 0.080f) * (kt < 0.002f ? kt / 0.002f : 1.0f);
        float kclick = expf(-kt / 0.0024f) * 0.42f * sinf(kick_phase * 2.5f);
        float kick = 0.50f * kick_amp * tanhf((sinf(kick_phase) * kenv + kclick) * 1.75f);

        // 2) Snare / clap
        float snt = (float)snare_age / sr;
        snare_phase += (AD_MUSIC_TWO_PI * (175.0f + 85.0f * expf(-snt / 0.012f))) / sr;
        float sn_body = sinf(snare_phase) * expf(-snt / 0.022f) * 0.55f;
        float sn_n = noise_bipolar(&rng);
        sn_lp += 0.55f * (sn_n - sn_lp);
        sn_bp += 0.22f * (sn_lp - sn_bp);
        float clap_bump = (snt > 0.009f) ? expf(-(snt - 0.009f) / 0.018f) * 0.62f : 0.0f;
        float sn_nenv = expf(-snt / 0.026f) + clap_bump * 0.48f;
        float snare = 0.32f * snare_amp * tanhf((sn_body + (sn_lp - sn_bp) * sn_nenv * 1.25f) * 1.35f);

        // 3) Sidechained octave bass (alternating root / fifth / octave by section)
        float duck = (sec == 2u && bar_in_sec < 4u) ? (0.45f + 0.55f * (1.0f - expf(-kt / 0.085f)))
                                                    : (0.16f + 0.84f * (1.0f - expf(-kt / 0.068f)));
        float bmult = ((step & 2u) != 0u) ? 2.0f : 1.0f;
        if (sec == 3u && (step == 13u || step == 15u)) bmult = 1.4983f; // fifth bounce
        bass_phase += (AD_MUSIC_TWO_PI * k_bass_root[chord_id] * bmult) / sr;
        float b_raw = sinf(bass_phase) + 0.52f * sinf(2.0f * bass_phase)
                    + 0.26f * sinf(3.0f * bass_phase) + 0.12f * sinf(4.0f * bass_phase);
        float b_env = 0.55f + 0.45f * expf(-fmodf((float)bar_pos / sr, half_beat_s) / (0.065f * tempo_scale));
        lp_bass += 0.25f * (b_raw - lp_bass);
        float bass = (sec == 0u && bar_in_sec < 4u ? 0.18f : 0.24f) * tanhf(lp_bass * 1.35f) * b_env * duck;

        // 4) Sidechained wide chord pad/stab
        float s_raw = 0.0f;
        for (int c = 0; c < 3; ++c) {
            stab_p[c] += (AD_MUSIC_TWO_PI * k_chords[chord_id][c]) / sr;
            s_raw += saw_pad_osc(stab_p[c], k_chords[chord_id][c]);
        }
        lp_stab += lp_cut_stab * (s_raw * 0.33f - lp_stab);
        float stab = (sec == 2u ? 0.20f : 0.13f) * lp_stab * duck;

        // 5) Sparkly 16th-note background arp
        float af_chirp = arp_freq * (1.0f + 0.012f * expf(-arp_t / 0.007f));
        arp_p += (AD_MUSIC_TWO_PI * af_chirp) / sr;
        float a_env = expf(-arp_t / (0.068f * tempo_scale)) * (arp_t < 0.003f ? arp_t / 0.003f : 1.0f);
        lp_arp += lp_cut_arp * (bright_lead_osc(arp_p, af_chirp) - lp_arp);
        float arp_sig = (sec >= 1u ? 0.14f : 0.22f) * tanhf(lp_arp * 1.2f) * a_env * (0.45f + 0.55f * duck);

        // 6) Portamento detuned Hyperpop topline lead (Sections B, C, D)
        lead_freq += (lead_target - lead_freq) * ((sec == 2u) ? 0.0055f : 0.012f);
        float vib = (sec == 2u) ? (1.0f + 0.005f * sinf(lead_t * 36.0f)) : 1.0f;
        float lf = lead_freq * vib;
        lead_p1 += (AD_MUSIC_TWO_PI * lf) / sr;
        lead_p2 += (AD_MUSIC_TWO_PI * (lf * 1.0065f)) / sr;
        float l_raw = 0.55f * bright_lead_osc(lead_p1, lf) + 0.45f * bright_lead_osc(lead_p2, lf);
        float l_env = expf(-lead_t / lead_dur) * (lead_t < 0.004f ? lead_t / 0.004f : 1.0f);
        lp_lead += 0.56f * (l_raw - lp_lead);
        float lead_sig = 0.23f * lead_active * tanhf(lp_lead * 1.25f) * l_env * (0.55f + 0.45f * duck);

        // 7) Crisp hi-hat groove + glitch rolls
        float ht = (float)hat_age / sr, hn = noise_bipolar(&rng);
        float hat_bp = hn - hat_hp_st;
        hat_hp_st += (is_turn && step >= 12u ? 0.34f : 0.48f) * (hn - hat_hp_st);
        hat_lp += 0.72f * (hat_bp - hat_lp);
        float henv = expf(-ht / hat_decay) * (ht < 0.0012f ? ht / 0.0012f : 1.0f);
        float hat = 0.13f * hat_amp * hat_lp * henv;

        mix[i] = kick + snare + bass + stab + arp_sig + lead_sig + hat;
        dly[i] = lead_sig * 0.90f + arp_sig * 0.55f + snare * 0.20f;
        if (kick_age < bar_n) kick_age++;
        if (snare_age < bar_n) snare_age++;
        if (hat_age < bar_n) hat_age++;
        arp_t += 1.0f / sr;
        lead_t += 1.0f / sr;
    }

    // BPM-synced wrapped dotted-16th echo (3/8 beat) for seamless spatial tail.
    const uint32_t delay_samp = (beat_n * 3u) / 8u;
    float del_lp = 0.0f;
    for (uint32_t i = 0; i < total_n; ++i) {
        del_lp += 0.36f * (dly[i] - del_lp);
        mix[(i + delay_samp) % total_n] += 0.22f * del_lp;
        mix[(i + 2u * delay_samp) % total_n] += 0.08f * del_lp;
    }

    // Gentle bus glue, 25 ms seamless wrap fade, normalize to peak 0.62 headroom.
    const uint32_t fade_n = (AD_MUSIC_SR * 25u) / 1000u;
    for (uint32_t i = 0; i < total_n; ++i) mix[i] = tanhf(mix[i] * 1.32f);
    for (uint32_t i = 0; i < fade_n; ++i) {
        float g = (float)i / (float)fade_n;
        mix[i] *= g;
        mix[total_n - 1u - i] *= g;
    }
    float peak = 0.0f;
    for (uint32_t i = 0; i < total_n; ++i) {
        float a = fabsf(mix[i]);
        if (a > peak) peak = a;
    }
    float gain = (peak > 1e-6f) ? (0.62f / peak) : 0.0f;
    for (uint32_t i = 0; i < total_n; ++i) {
        g_music_dry[i] = (int16_t)(mclamp(mix[i] * gain, -1.0f, 1.0f) * 32767.0f);
    }
    free(dly); free(mix);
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
    for (uint32_t i = 0; i < g_music_samples; ++i) {
        int32_t v = ((int32_t)g_music_dry[i] * vol_q15) >> 15;
        g_music_out[i] = (int16_t)(v > 32767 ? 32767 : (v < -32768 ? -32768 : v));
    }
    memset(&g_music_hdr, 0, sizeof(WAVEHDR));
    g_music_hdr.lpData = (LPSTR)g_music_out;
    g_music_hdr.dwBufferLength = (DWORD)(g_music_samples * sizeof(int16_t));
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
    if (synthesize_hyperpop_loop() != 0) { g_music_errors++; return -1; }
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
    if (g_music_wave) { waveOutClose(g_music_wave); g_music_wave = NULL; }
    g_music_initialized = 0;
}

void ad_music_set_volume(float vol) {
    float clamped = mclamp(vol, 0.0f, 1.0f);
    if (fabsf(clamped - g_music_volume) < 0.001f && g_music_prepared == (clamped > 0.0001f)) return;
    g_music_volume = clamped;
    apply_music_playback();
}

float ad_music_get_volume(void) { return g_music_volume; }
int32_t ad_music_get_bpm(void) { return g_music_bpm; }
void ad_music_set_bpm(int32_t bpm) {
    int32_t target = snap_music_bpm(bpm);
    if (target == g_music_bpm && g_music_synth_done) return;
    stop_music_playback();
    g_music_bpm = target;
    g_music_synth_done = 0;
    if (synthesize_hyperpop_loop() != 0) { g_music_errors++; return; }
    apply_music_playback();
}
int32_t ad_music_error_count(void) { return g_music_errors; }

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

// Procedural bright Hyperpop / Glitch-Electropop loop (16 bars, ~25.6s @ 150 BPM, 22050 Hz mono PCM).
// Built on the original driving e3350dd groove (no clashing second lead or half-time drop):
//   Bars  0- 3: F#m -> D -> A -> E   (core sparkly groove)
//   Bars  4- 7: F#m -> D -> A -> E   (octave sparkle lift + pickup hats)
//   Bars  8-11: D   -> E -> F#m -> C#m (harmonic variation, full 4-on-floor energy)
//   Bars 12-15: D   -> E -> A   -> E   (anthemic lift + crisp glitch turnaround)
// Single hardware-looped WAVEHDR keeps runtime CPU overhead at 0%.
#define AD_MUSIC_SR      22050u
#define AD_MUSIC_BARS    16u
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

// Band-limited bright hybrid saw/square oscillator to stay sparkly with minimal aliasing at 22050 Hz.
static float bright_lead_osc(float phase, float freq) {
    float y = sinf(phase);
    if (freq * 2.0f < 7800.0f) y += 0.48f * sinf(2.0f * phase);
    if (freq * 3.0f < 7800.0f) y += 0.36f * sinf(3.0f * phase);
    if (freq * 4.0f < 7800.0f) y += 0.20f * sinf(4.0f * phase);
    if (freq * 5.0f < 7800.0f) y += 0.14f * sinf(5.0f * phase);
    return y * 0.56f;
}

static void record_music_err(const char* op, MMRESULT mr) {
    char msg[128];
    if (waveOutGetErrorTextA(mr, msg, (UINT)sizeof(msg)) != MMSYSERR_NOERROR) msg[0] = '\0';
    g_music_errors++;
    fprintf(stderr, "[ad_music] %s failed (MMRESULT=%u) %s\n", op, (unsigned)mr, msg);
}

// 5-chord palette in A major / F# minor: 0:F#m, 1:D, 2:A, 3:E, 4:C#m
static const float k_bass_roots[5] = { 92.50f, 73.42f, 55.00f, 82.41f, 69.30f };
static const float k_chords[5][3] = {
    { 185.00f, 220.00f, 277.18f }, // F#m
    { 185.00f, 220.00f, 293.66f }, // D
    { 164.81f, 220.00f, 277.18f }, // A
    { 164.81f, 207.65f, 246.94f }, // E
    { 164.81f, 207.65f, 277.18f }  // C#m
};

static const uint8_t k_bar_chords[AD_MUSIC_BARS] = {
    0, 1, 2, 3,   // A: Classic driving F#m-D-A-E
    0, 1, 2, 3,   // B: Octave lift F#m-D-A-E
    1, 3, 0, 4,   // C: Bright shift D-E-F#m-C#m
    1, 3, 2, 3    // D: Lift & resolve D-E-A-E
};

static const float k_arp[5][16] = {
    // 0: F#m
    { 369.99f, 554.37f, 659.25f, 440.00f, 369.99f, 440.00f, 554.37f, 739.99f,
      659.25f, 554.37f, 440.00f, 554.37f, 659.25f, 554.37f, 880.00f, 659.25f },
    // 1: D
    { 293.66f, 440.00f, 587.33f, 369.99f, 440.00f, 554.37f, 587.33f, 739.99f,
      659.25f, 587.33f, 440.00f, 739.99f, 587.33f, 440.00f, 739.99f, 659.25f },
    // 2: A
    { 440.00f, 659.25f, 880.00f, 554.37f, 493.88f, 554.37f, 659.25f, 880.00f,
      659.25f, 554.37f, 493.88f, 659.25f, 880.00f, 659.25f, 554.37f, 493.88f },
    // 3: E
    { 329.63f, 493.88f, 659.25f, 415.30f, 493.88f, 659.25f, 830.61f, 987.77f,
      830.61f, 659.25f, 493.88f, 830.61f, 739.99f, 659.25f, 493.88f, 830.61f },
    // 4: C#m
    { 277.18f, 415.30f, 554.37f, 329.63f, 415.30f, 493.88f, 554.37f, 659.25f,
      830.61f, 659.25f, 554.37f, 493.88f, 554.37f, 659.25f, 830.61f, 987.77f }
};

static const float k_turnaround_arp[4] = { 554.37f, 659.25f, 739.99f, 987.77f };

static int32_t synthesize_hyperpop_loop(void) {
    if (g_music_synth_done) return 0;
    uint32_t bpm = (uint32_t)g_music_bpm;
    uint32_t six_n = (AD_MUSIC_SR * 15u) / bpm;          // exact 16th-note samples
    uint32_t beat_n = six_n * 4u;
    uint32_t bar_n = beat_n * 4u;
    uint32_t total_n = bar_n * AD_MUSIC_BARS;
    float beat_s = (float)beat_n / (float)AD_MUSIC_SR;
    float half_beat_s = beat_s * 0.5f;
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
    float stab_p[3] = { 0.0f, 0.0f, 0.0f }, lead_p1 = 0.0f, lead_p2 = 0.0f;
    float lp_bass = 0.0f, lp_stab = 0.0f, lp_lead = 0.0f;
    float sn_lp = 0.0f, sn_bp = 0.0f, hat_lp = 0.0f, hat_hp_st = 0.0f;
    uint32_t kick_age = bar_n, snare_age = bar_n;
    uint32_t hat_age = bar_n, last_step = 0xFFFFFFFFu, last_sub = 0xFFFFFFFFu;
    float kick_amp = 1.0f, hat_amp = 0.0f, hat_decay = 0.018f * tempo_scale;
    float lead_freq = k_arp[0][0], lead_note_t = 0.0f;

    for (uint32_t i = 0; i < total_n; ++i) {
        uint32_t bar = i / bar_n, bar_pos = i % bar_n;
        uint32_t phrase = bar >> 2u;              // 0, 1, 2, 3 (4 bars each)
        uint32_t bar_in_p = bar & 3u;
        uint32_t chord_id = k_bar_chords[bar];
        uint32_t step = bar_pos / six_n;
        uint32_t half_step = ((bar_pos % six_n) >= (six_n / 2u)) ? 1u : 0u;
        uint32_t g_step = bar * 16u + step, g_sub = g_step * 2u + half_step;
        int is_turnaround = (bar_in_p == 3u);

        if (g_step != last_step) {
            last_step = g_step;
            int do_kick = ((step & 3u) == 0u)
                       || ((bar & 1u) == 1u && step == 14u)
                       || (phrase == 3u && bar_in_p == 2u && step == 10u);
            if (is_turnaround && step == 15u && (phrase == 1u || phrase == 3u)) do_kick = 0;
            if (do_kick) {
                kick_phase = 0.0f; kick_age = 0u;
                kick_amp = ((step & 3u) == 0u) ? 1.0f : 0.85f;
            }
            if (step == 4u || step == 12u || (is_turnaround && step == 15u)) {
                snare_phase = 0.0f; snare_age = 0u;
            }
            if ((step & 1u) == 1u || (step & 3u) == 2u || (phrase == 1u && step == 14u) || (phrase == 3u && (step & 3u) == 0u)) {
                hat_age = 0u;
                int open_h = ((step & 3u) == 2u);
                hat_amp = open_h ? 1.0f : (((step & 3u) == 3u) ? 0.55f : 0.35f);
                hat_decay = (open_h ? 0.036f : 0.015f) * tempo_scale;
            }
            // Single clean sparkly arp lead — varied pattern & gentle octave lift per 4-bar phrase
            uint32_t arp_idx = (phrase == 2u) ? (15u - step)
                             : (phrase == 3u && (bar_in_p & 1u)) ? ((step * 3u) & 15u)
                             : step;
            float lf = (is_turnaround && step >= 12u && phrase != 2u)
                     ? k_turnaround_arp[step - 12u]
                     : k_arp[chord_id][arp_idx];
            if (phrase == 1u && (step == 6u || step == 14u) && lf < 620.0f) lf *= 2.0f;
            if (phrase == 3u && bar_in_p >= 2u && lf < 500.0f) lf *= 2.0f;
            lead_freq = lf;
            lead_note_t = 0.0f;
        }
        if (g_sub != last_sub) {
            last_sub = g_sub;
            if (is_turnaround && step >= 12u && half_step == 1u) {
                hat_age = 0u; hat_decay = 0.012f * tempo_scale;
                hat_amp = 0.55f + 0.10f * (float)(step - 12u); // crisp 32nd glitch roll
            }
            if ((phrase == 1u || phrase == 3u) && is_turnaround && step >= 14u && half_step == 1u) {
                lead_freq = (step == 15u) ? 1108.7f : 987.77f;
                lead_note_t = 0.0f;
            }
        }

        // 1) Punchy hyperpop kick.
        float kt = (float)kick_age / sr;
        kick_phase += (AD_MUSIC_TWO_PI * (50.0f + 160.0f * expf(-kt / 0.022f))) / sr;
        float kenv = expf(-kt / 0.082f) * (kt < 0.002f ? kt / 0.002f : 1.0f);
        float kclick = expf(-kt / 0.0025f) * 0.42f * sinf(kick_phase * 2.4f);
        float kick = 0.50f * kick_amp * tanhf((sinf(kick_phase) * kenv + kclick) * 1.75f);

        // 2) Snappy clap + snare.
        float snt = (float)snare_age / sr;
        snare_phase += (AD_MUSIC_TWO_PI * (180.0f + 80.0f * expf(-snt / 0.012f))) / sr;
        float sn_body = sinf(snare_phase) * expf(-snt / 0.022f) * 0.55f;
        float sn_n = noise_bipolar(&rng);
        sn_lp += 0.55f * (sn_n - sn_lp);
        sn_bp += 0.22f * (sn_lp - sn_bp);
        float clap_bump = (snt > 0.009f) ? expf(-(snt - 0.009f) / 0.018f) * 0.65f : 0.0f;
        float sn_nenv = expf(-snt / 0.026f) + clap_bump * 0.50f;
        float snare = 0.34f * tanhf((sn_body + (sn_lp - sn_bp) * sn_nenv * 1.25f) * 1.35f);

        // 3) Sidechained octave bass with subtle fifth bounce in phrase D.
        float duck = 0.16f + 0.84f * (1.0f - expf(-kt / 0.068f));
        float bmult = ((step & 2u) != 0u) ? 2.0f : 1.0f;
        if (phrase == 3u && step == 15u) bmult = 1.4983f;
        bass_phase += (AD_MUSIC_TWO_PI * k_bass_roots[chord_id] * bmult) / sr;
        float b_raw = sinf(bass_phase) + 0.55f * sinf(2.0f * bass_phase)
                    + 0.28f * sinf(3.0f * bass_phase) + 0.14f * sinf(4.0f * bass_phase);
        float b_env = 0.55f + 0.45f * expf(-fmodf((float)bar_pos / sr, half_beat_s) / (0.065f * tempo_scale));
        lp_bass += 0.25f * (b_raw - lp_bass);
        float bass = 0.26f * tanhf(lp_bass * 1.35f) * b_env * duck;

        // 4) Sidechained chord pad/stab with gentle phrase brightness lift.
        float s_raw = 0.0f;
        for (int c = 0; c < 3; ++c) {
            stab_p[c] += (AD_MUSIC_TWO_PI * k_chords[chord_id][c]) / sr;
            s_raw += bright_lead_osc(stab_p[c], k_chords[chord_id][c]);
        }
        float stab_cut = (phrase == 2u) ? 0.22f : (phrase == 3u ? 0.19f : 0.15f);
        lp_stab += stab_cut * (s_raw * 0.33f - lp_stab);
        float stab = 0.14f * lp_stab * duck;

        // 5) Crisp sparkly detuned 16th-note hyperpop lead (the signature e3350dd sound).
        float l_freq_chirp = lead_freq * (1.0f + 0.014f * expf(-lead_note_t / 0.008f));
        lead_p1 += (AD_MUSIC_TWO_PI * l_freq_chirp) / sr;
        lead_p2 += (AD_MUSIC_TWO_PI * (l_freq_chirp * 1.0055f)) / sr;
        float l_raw = 0.55f * bright_lead_osc(lead_p1, l_freq_chirp)
                    + 0.45f * bright_lead_osc(lead_p2, l_freq_chirp);
        float l_env = expf(-lead_note_t / (0.088f * tempo_scale)) * (lead_note_t < 0.003f ? lead_note_t / 0.003f : 1.0f);
        float lead_cut = (phrase == 1u || phrase == 3u) ? 0.60f : 0.54f;
        lp_lead += lead_cut * (l_raw - lp_lead);
        float lead = 0.24f * tanhf(lp_lead * 1.25f) * l_env * (0.45f + 0.55f * duck);

        // 6) Crisp hi-hat groove + 32nd-note glitch rolls.
        float ht = (float)hat_age / sr, hn = noise_bipolar(&rng);
        float hat_bp = hn - hat_hp_st;
        hat_hp_st += (is_turnaround && step >= 12u ? 0.35f : 0.48f) * (hn - hat_hp_st);
        hat_lp += 0.72f * (hat_bp - hat_lp);
        float henv = expf(-ht / hat_decay) * (ht < 0.0012f ? ht / 0.0012f : 1.0f);
        float hat = 0.14f * hat_amp * hat_lp * henv;

        mix[i] = kick + snare + bass + stab + lead + hat;
        dly[i] = lead * 0.85f + snare * 0.25f + hat * 0.20f;
        if (kick_age < bar_n) kick_age++;
        if (snare_age < bar_n) snare_age++;
        if (hat_age < bar_n) hat_age++;
        lead_note_t += 1.0f / sr;
    }

    // BPM-synced wrapped dotted-16th echo (3/8 beat) for seamless harmonic loop tail.
    const uint32_t delay_samp = (beat_n * 3u) / 8u;
    float del_lp = 0.0f;
    for (uint32_t i = 0; i < total_n; ++i) {
        del_lp += 0.36f * (dly[i] - del_lp);
        mix[(i + delay_samp) % total_n] += 0.22f * del_lp;
        mix[(i + 2u * delay_samp) % total_n] += 0.08f * del_lp;
    }

    // Seamless 20 ms fade + gentle bus glue + normalize to peak ~0.62 headroom.
    const uint32_t fade_n = (AD_MUSIC_SR * 20u) / 1000u;
    for (uint32_t i = 0; i < total_n; ++i) mix[i] = tanhf(mix[i] * 1.35f);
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

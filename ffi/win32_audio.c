#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>
#include <mmsystem.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "ad_audio.h"

#define AD_AUDIO_SAMPLE_RATE 44100u
#define AD_AUDIO_NUM_SLOTS 8u
#define AD_AUDIO_PI 3.14159265358979323846f
#define AD_AUDIO_TWO_PI (2.0f * AD_AUDIO_PI)

#define AD_HIT_MS 28u
#define AD_MISS_MS 28u
#define AD_KILL_MS 115u
#define AD_ROUND_DONE_MS 240u
#define AD_SHOT_MS 14u
#define AD_TRACK_HIT_MS 14u

#define AD_HIT_SAMPLES ((AD_AUDIO_SAMPLE_RATE * AD_HIT_MS) / 1000u)
#define AD_MISS_SAMPLES ((AD_AUDIO_SAMPLE_RATE * AD_MISS_MS) / 1000u)
#define AD_KILL_SAMPLES ((AD_AUDIO_SAMPLE_RATE * AD_KILL_MS) / 1000u)
#define AD_ROUND_DONE_SAMPLES ((AD_AUDIO_SAMPLE_RATE * AD_ROUND_DONE_MS) / 1000u)
#define AD_SHOT_SAMPLES ((AD_AUDIO_SAMPLE_RATE * AD_SHOT_MS) / 1000u)
#define AD_TRACK_HIT_SAMPLES ((AD_AUDIO_SAMPLE_RATE * AD_TRACK_HIT_MS) / 1000u)
#define AD_AUDIO_MAX_SAMPLES AD_ROUND_DONE_SAMPLES

typedef enum AdSoundId {
    AD_SOUND_HIT = 0,
    AD_SOUND_MISS = 1,
    AD_SOUND_KILL = 2,
    AD_SOUND_ROUND_DONE = 3,
    AD_SOUND_SHOT = 4,
    AD_SOUND_TRACK_HIT = 5,
    AD_SOUND_COUNT = 6
} AdSoundId;

typedef struct AdSoundBank {
    int16_t pcm[AD_AUDIO_MAX_SAMPLES];
    uint32_t sample_count;
} AdSoundBank;

typedef struct AdAudioSlot {
    WAVEHDR hdr;
    int32_t prepared;
    int16_t pcm[AD_AUDIO_MAX_SAMPLES];
} AdAudioSlot;

static HWAVEOUT g_hwave = NULL;
static AdAudioSlot g_slots[AD_AUDIO_NUM_SLOTS];
static AdSoundBank g_sounds[AD_SOUND_COUNT];
static float g_scratch[AD_AUDIO_MAX_SAMPLES];
static uint32_t g_next_slot = 0;
static float g_volume = 0.75f;
static int32_t g_initialized = 0;
static int32_t g_synth_done = 0;
static int32_t g_error_count = 0;

static float clampf(float v, float lo, float hi) {
    if (!(v == v)) {
        return lo;
    }
    if (v < lo) {
        return lo;
    }
    if (v > hi) {
        return hi;
    }
    return v;
}

static float envelope_fade(float t, float dur, float fade_in, float fade_out) {
    float g = 1.0f;
    if (fade_in > 0.0f && t < fade_in) {
        g = t / fade_in;
    }
    if (fade_out > 0.0f && t > dur - fade_out) {
        float rem = (dur - t) / fade_out;
        if (rem < g) {
            g = rem;
        }
    }
    return clampf(g, 0.0f, 1.0f);
}

static void bake_sound(AdSoundId id, uint32_t len, float target_peak) {
    float peak = 0.0f;
    for (uint32_t i = 0; i < len; ++i) {
        float a = fabsf(g_scratch[i]);
        if (a > peak) {
            peak = a;
        }
    }
    float gain = (peak > 1e-6f) ? (target_peak / peak) : 0.0f;
    AdSoundBank* dst = &g_sounds[id];
    dst->sample_count = len;
    for (uint32_t i = 0; i < len; ++i) {
        float s = clampf(g_scratch[i] * gain, -1.0f, 1.0f);
        dst->pcm[i] = (int16_t)(s * 32767.0f);
    }
}

static void synth_hit(void) {
    // Deeper, punchier tactile hit/pop sound for high-tempo clicking (e.g. 1w6ts).
    const float sr = (float)AD_AUDIO_SAMPLE_RATE;
    const float dur = (float)AD_HIT_SAMPLES / sr;
    float body_phase = 0.0f;
    for (uint32_t i = 0; i < AD_HIT_SAMPLES; ++i) {
        float t = (float)i / sr;
        float frac = t / dur;
        float body_freq = 250.0f - 115.0f * frac;
        body_phase += (AD_AUDIO_TWO_PI * body_freq) / sr;
        float body_env = expf(-t / 0.011f) * envelope_fade(t, dur, 0.0008f, 0.0025f);
        float tick_env = expf(-t / 0.0055f) * envelope_fade(t, dur, 0.0006f, 0.002f);
        float click = expf(-t / 0.0018f) * sinf(AD_AUDIO_TWO_PI * 1650.0f * t);
        float body = sinf(body_phase) * body_env;
        float tick = (sinf(AD_AUDIO_TWO_PI * 620.0f * t) + 0.20f * sinf(AD_AUDIO_TWO_PI * 1240.0f * t)) * tick_env;
        g_scratch[i] = 0.80f * body + 0.52f * tick + 0.14f * click;
    }
    bake_sound(AD_SOUND_HIT, AD_HIT_SAMPLES, 0.94f);
}

static void synth_miss(void) {
    const float sr = (float)AD_AUDIO_SAMPLE_RATE;
    const float dur = (float)AD_MISS_SAMPLES / sr;
    float phase = 0.0f;
    for (uint32_t i = 0; i < AD_MISS_SAMPLES; ++i) {
        float t = (float)i / sr;
        float frac = t / dur;
        float freq = 128.0f - 42.0f * frac;
        phase += (AD_AUDIO_TWO_PI * freq) / sr;
        float env = expf(-t / 0.0095f) * envelope_fade(t, dur, 0.0015f, 0.0025f);
        g_scratch[i] = (sinf(phase) + 0.14f * sinf(2.0f * phase)) * env;
    }
    bake_sound(AD_SOUND_MISS, AD_MISS_SAMPLES, 0.42f);
}

static void synth_kill(void) {
    // Deeper warm two-tone kill/GO chime with subtle sub-punch onset.
    const float sr = (float)AD_AUDIO_SAMPLE_RATE;
    const float dur = (float)AD_KILL_SAMPLES / sr;
    const float split = 0.040f;
    const float note1_dur = 0.056f;
    const float note2_dur = dur - split;
    float sub_phase = 0.0f;
    for (uint32_t i = 0; i < AD_KILL_SAMPLES; ++i) {
        float t = (float)i / sr;
        float sub_freq = 165.0f - 75.0f * (t / dur);
        sub_phase += (AD_AUDIO_TWO_PI * sub_freq) / sr;
        float sample = 0.65f * sinf(sub_phase) * expf(-t / 0.022f) * envelope_fade(t, dur, 0.0012f, 0.004f);
        if (t <= note1_dur) {
            float env1 = expf(-t / 0.024f) * envelope_fade(t, note1_dur, 0.0015f, 0.008f);
            sample += 0.62f * (sinf(AD_AUDIO_TWO_PI * 440.0f * t)
                    + 0.22f * sinf(AD_AUDIO_TWO_PI * 880.0f * t)) * env1;
        }
        if (t >= split) {
            float u = t - split;
            float env2 = expf(-u / 0.036f) * envelope_fade(u, note2_dur, 0.002f, 0.005f);
            sample += 0.68f * (sinf(AD_AUDIO_TWO_PI * 587.33f * u)
                    + 0.18f * sinf(AD_AUDIO_TWO_PI * 1174.66f * u)) * env2;
        }
        g_scratch[i] = sample;
    }
    bake_sound(AD_SOUND_KILL, AD_KILL_SAMPLES, 0.96f);
}

static void synth_round_done(void) {
    const float sr = (float)AD_AUDIO_SAMPLE_RATE;
    const float dur = (float)AD_ROUND_DONE_SAMPLES / sr;
    static const float notes[3] = { 261.63f, 329.63f, 392.00f }; // C4, E4, G4 (warmer octave)
    static const float starts[3] = { 0.0f, 0.050f, 0.100f };
    for (uint32_t i = 0; i < AD_ROUND_DONE_SAMPLES; ++i) {
        float t = (float)i / sr;
        float sample = 0.0f;
        for (int n = 0; n < 3; ++n) {
            if (t >= starts[n]) {
                float u = t - starts[n];
                float ndur = dur - starts[n];
                float env = expf(-u / 0.072f) * envelope_fade(u, ndur, 0.003f, 0.015f);
                float f = notes[n];
                sample += (sinf(AD_AUDIO_TWO_PI * f * u)
                        + 0.16f * sinf(AD_AUDIO_TWO_PI * 2.0f * f * u)) * env;
            }
        }
        g_scratch[i] = sample;
    }
    bake_sound(AD_SOUND_ROUND_DONE, AD_ROUND_DONE_SAMPLES, 0.82f);
}

static void synth_shot(void) {
    // Very soft, crisp low-volume pulse so holding LMB feels responsive without fatigue.
    const float sr = (float)AD_AUDIO_SAMPLE_RATE;
    const float dur = (float)AD_SHOT_SAMPLES / sr;
    float phase = 0.0f;
    for (uint32_t i = 0; i < AD_SHOT_SAMPLES; ++i) {
        float t = (float)i / sr;
        float freq = 280.0f - 140.0f * (t / dur);
        phase += (AD_AUDIO_TWO_PI * freq) / sr;
        float env = expf(-t / 0.0050f) * envelope_fade(t, dur, 0.0005f, 0.002f);
        float click = expf(-t / 0.0014f) * sinf(AD_AUDIO_TWO_PI * 980.0f * t) * 0.25f;
        g_scratch[i] = (0.75f * sinf(phase) + click) * env;
    }
    bake_sound(AD_SOUND_SHOT, AD_SHOT_SAMPLES, 0.22f);
}

static void synth_track_hit(void) {
    // Subtle brighter tick when continuous tracking beam is on target.
    const float sr = (float)AD_AUDIO_SAMPLE_RATE;
    const float dur = (float)AD_TRACK_HIT_SAMPLES / sr;
    for (uint32_t i = 0; i < AD_TRACK_HIT_SAMPLES; ++i) {
        float t = (float)i / sr;
        float env = expf(-t / 0.0048f) * envelope_fade(t, dur, 0.0005f, 0.002f);
        g_scratch[i] = (sinf(AD_AUDIO_TWO_PI * 560.0f * t)
                     + 0.22f * sinf(AD_AUDIO_TWO_PI * 1120.0f * t)) * env;
    }
    bake_sound(AD_SOUND_TRACK_HIT, AD_TRACK_HIT_SAMPLES, 0.34f);
}

static void synthesize_all(void) {
    if (g_synth_done) {
        return;
    }
    synth_hit();
    synth_miss();
    synth_kill();
    synth_round_done();
    synth_shot();
    synth_track_hit();
    g_synth_done = 1;
}

static void record_mm_error(const char* op, MMRESULT mr) {
    char msg[128];
    if (waveOutGetErrorTextA(mr, msg, (UINT)sizeof(msg)) != MMSYSERR_NOERROR) {
        msg[0] = '\0';
    }
    g_error_count += 1;
    fprintf(stderr, "[ad_audio] %s failed (MMRESULT=%u) %s\n", op, (unsigned)mr, msg);
}

static void play_sound(AdSoundId id) {
    if (!g_initialized || g_hwave == NULL) {
        return;
    }
    float vol = g_volume;
    if (vol <= 0.0001f) {
        return;
    }
    const AdSoundBank* bank = &g_sounds[id];
    uint32_t count = bank->sample_count;
    DWORD byte_len = (DWORD)(count * sizeof(int16_t));

    AdAudioSlot* slot = NULL;
    for (uint32_t i = 0; i < AD_AUDIO_NUM_SLOTS; ++i) {
        uint32_t idx = (g_next_slot + i) % AD_AUDIO_NUM_SLOTS;
        AdAudioSlot* cand = &g_slots[idx];
        if (!cand->prepared || !(cand->hdr.dwFlags & WHDR_INQUEUE)) {
            slot = cand;
            g_next_slot = (idx + 1u) % AD_AUDIO_NUM_SLOTS;
            break;
        }
    }
    if (slot == NULL) {
        return;
    }

    int32_t vol_q15 = (int32_t)(vol * 32768.0f + 0.5f);
    if (vol_q15 > 32768) {
        vol_q15 = 32768;
    }
    for (uint32_t i = 0; i < count; ++i) {
        int32_t v = ((int32_t)bank->pcm[i] * vol_q15) >> 15;
        if (v > 32767) {
            v = 32767;
        } else if (v < -32768) {
            v = -32768;
        }
        slot->pcm[i] = (int16_t)v;
    }

    if (!slot->prepared || slot->hdr.dwBufferLength != byte_len) {
        if (slot->prepared) {
            waveOutUnprepareHeader(g_hwave, &slot->hdr, sizeof(WAVEHDR));
            slot->prepared = 0;
        }
        memset(&slot->hdr, 0, sizeof(WAVEHDR));
        slot->hdr.lpData = (LPSTR)slot->pcm;
        slot->hdr.dwBufferLength = byte_len;
        MMRESULT prep = waveOutPrepareHeader(g_hwave, &slot->hdr, sizeof(WAVEHDR));
        if (prep != MMSYSERR_NOERROR) {
            record_mm_error("waveOutPrepareHeader", prep);
            return;
        }
        slot->prepared = 1;
    }

    MMRESULT wr = waveOutWrite(g_hwave, &slot->hdr, sizeof(WAVEHDR));
    if (wr != MMSYSERR_NOERROR) {
        record_mm_error("waveOutWrite", wr);
    }
}

int32_t ad_audio_init(void) {
    if (g_initialized) {
        return 0;
    }
    synthesize_all();
    memset(g_slots, 0, sizeof(g_slots));
    g_next_slot = 0;

    WAVEFORMATEX wfx;
    memset(&wfx, 0, sizeof(wfx));
    wfx.wFormatTag = WAVE_FORMAT_PCM;
    wfx.nChannels = 1;
    wfx.nSamplesPerSec = AD_AUDIO_SAMPLE_RATE;
    wfx.wBitsPerSample = 16;
    wfx.nBlockAlign = (WORD)((wfx.nChannels * wfx.wBitsPerSample) / 8);
    wfx.nAvgBytesPerSec = wfx.nSamplesPerSec * wfx.nBlockAlign;
    wfx.cbSize = 0;

    MMRESULT mr = waveOutOpen(&g_hwave, WAVE_MAPPER, &wfx, 0, 0, CALLBACK_NULL);
    if (mr != MMSYSERR_NOERROR) {
        g_hwave = NULL;
        g_initialized = 0;
        record_mm_error("waveOutOpen", mr);
        return -1;
    }

    g_initialized = 1;
    return 0;
}

void ad_audio_shutdown(void) {
    if (!g_initialized && g_hwave == NULL) {
        return;
    }
    if (g_hwave != NULL) {
        waveOutReset(g_hwave);
        for (uint32_t i = 0; i < AD_AUDIO_NUM_SLOTS; ++i) {
            if (g_slots[i].prepared) {
                waveOutUnprepareHeader(g_hwave, &g_slots[i].hdr, sizeof(WAVEHDR));
                g_slots[i].prepared = 0;
            }
        }
        waveOutClose(g_hwave);
        g_hwave = NULL;
    }
    g_initialized = 0;
    g_next_slot = 0;
}

void ad_audio_set_volume(float vol) {
    g_volume = clampf(vol, 0.0f, 1.0f);
}

float ad_audio_get_volume(void) {
    return g_volume;
}

void ad_audio_play_hit(void) {
    play_sound(AD_SOUND_HIT);
}

void ad_audio_play_miss(void) {
    play_sound(AD_SOUND_MISS);
}

void ad_audio_play_kill(void) {
    play_sound(AD_SOUND_KILL);
}

void ad_audio_play_round_done(void) {
    play_sound(AD_SOUND_ROUND_DONE);
}

void ad_audio_play_shot(void) {
    play_sound(AD_SOUND_SHOT);
}

void ad_audio_play_track_hit(void) {
    play_sound(AD_SOUND_TRACK_HIT);
}

int32_t ad_audio_error_count(void) {
    return g_error_count;
}

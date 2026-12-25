#pragma once
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

// Lifecycle (idempotent; degrades cleanly if no audio device is available)
int32_t ad_audio_init(void);
void ad_audio_shutdown(void);

// Master output volume clamped to [0.0f, 1.0f] (default 0.5f)
void ad_audio_set_volume(float vol);
float ad_audio_get_volume(void);

// Non-blocking synthesized PCM feedback cues (safe no-ops if uninitialized)
void ad_audio_play_hit(void);
void ad_audio_play_miss(void);
void ad_audio_play_kill(void);
void ad_audio_play_round_done(void);
void ad_audio_play_shot(void);
void ad_audio_play_track_hit(void);

// Cumulative WinMM audio error counter
int32_t ad_audio_error_count(void);

// Procedural ambient electronic background music loop (zero deps, independent volume [0.0f, 1.0f])
int32_t ad_music_init(void);
void ad_music_shutdown(void);
void ad_music_set_volume(float vol);
float ad_music_get_volume(void);
void ad_music_set_bpm(int32_t bpm);
int32_t ad_music_get_bpm(void);
int32_t ad_music_error_count(void);

#ifdef __cplusplus
}
#endif

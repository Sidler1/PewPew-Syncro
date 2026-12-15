===== PEWPEW BENCH REPORT =====
status: ok
mode: separation quality (Bandit v2 multi worker of the pipeline step; metrics with Silero VAD on the CPU)
separation: extra rocm, parts of 300 s with 5 s overlap, language ja
commit: 591ef9f-dirty
modified: benchmarks/clips/overlord-ranges.json
date: 2026-12-15T02:36:49+01:00
GPU: AMD Radeon RX 9070, VRAM 15.9 GiB
CPU: Intel(R) Core(TM) i5-14600KF, cores 14 physical / 20 logical, RAM 62.3 GiB
OS: Linux 7.3.8-1-cachyos

human reference clips (cues timed by people, offset checked; not part of the TOTAL above)
scored on the human-timed cues of the named clips only, apart from the other clips; the same columns as above; audio of these clips: excerpts-human/ and stems-human/ next to the result file (git-ignored, never committed)
clip               audio s  cues  leakage  mix_speech  RMS in cues dB  loss out of cues dB  leak_floor  voice_dB  wall s  peak VRAM GiB  peak RSS GiB
overlord-dialogue     33.0     7    0.000       0.806           -14.1                 -7.0       0.054      -0.2    18.8           1.30          1.96
overlord-fight        30.0     5    0.000       0.782            -5.7                -19.1       0.000      -1.7    18.1           1.30          2.11
overlord-music        45.0    11    0.189       0.546            -0.4                -20.0       0.024     -15.7    22.2           1.30          2.20
overlord-quiet        32.0    10    0.000       0.660           -10.5                 -5.4       0.058      -0.9    18.8           1.30          2.12
HUMAN TOTAL          140.0    33    0.047       0.699            -7.6                -12.9       0.034      -4.6    77.9           1.30          2.20

clip                     stem  RMS in cues dB  leakage
overlord-dialogue  background           -14.1    0.000
overlord-dialogue       music           -14.1    0.000
overlord-dialogue     effects           -40.7    0.000
overlord-fight     background            -5.7    0.000
overlord-fight          music            -8.4    0.000
overlord-fight        effects           -13.8    0.205
overlord-music     background            -0.4    0.189
overlord-music          music            -0.4    0.189
overlord-music        effects           -41.1    0.000
overlord-quiet     background           -10.5    0.000
overlord-quiet          music           -10.6    0.000
overlord-quiet        effects           -31.2    0.000
HUMAN TOTAL        background            -7.6    0.047
HUMAN TOTAL             music            -8.4    0.047
HUMAN TOTAL           effects           -31.7    0.051

Results: benchmarks/results/separation/20261215T013519Z/result.json

result JSON (one line):
{"timestamp":"2026-12-15T01:35:19+00:00","mode":"separation","settings":{"separation_extra":"rocm","separation_model":"bandit-v2-multi","inference_batch_size":1,"language":"ja","part_seconds":300.0,"overlap_seconds":5.0,"excerpt_seconds":20.0,"seam_part_seconds":45.0,"seam_overlap_seconds":5.0,"seam_window_seconds":2.5},"system":{"commit":"591ef9f-dirty","modified":"benchmarks/clips/overlord-ranges.json","date":"2026-12-15T02:36:49+01:00","gpu":"AMD Radeon RX 9070","vram_total":"15.9 GiB","torch":"2.15.0+rocm7.14","torch_hip":"7.14.60850","torch_cuda":"none","rocm":"10.2.0","env":"none","cpu_model":"Intel(R) Core(TM) i5-14600KF","cpu_cores":"14 physical / 20 logical","ram_total":"62.3 GiB","os":"Linux 7.3.8-1-cachyos","ollama":"unknown"},"clips":{},"total":null,"human_reference":{"note":"scored on the human-timed cues of the named clips only, apart from the other clips; the same columns as above; audio of these clips: excerpts-human/ and stems-human/ next to the result file (git-ignored, never committed)","clips":{"overlord-dialogue":{"audio_seconds":33.003,"cues":7,"cue_seconds":18.29,"mix_speech_in_cues":0.8064516129032256,"voice_leakage":0.0,"rms_ratio_db":-14.050065491912353,"music_effects_loss_db":-7.013665065225294,"leakage_floor":0.05437496532208849,"voice_rms_in_cues_db":-0.23593624439852984,"si_sdr_voice_db":null,"si_sdr_background_db":null,"speech_in_background_db":null,"stems":{"background":{"rms_in_cues_db":-14.050065491912353,"leakage":0.0},"music":{"rms_in_cues_db":-14.140113322061495,"leakage":0.0},"effects":{"rms_in_cues_db":-40.70903345300443,"leakage":0.0}},"wall_seconds":18.81,"extract_seconds":0.11,"model_seconds":17.74,"mix_seconds":0.06,"peak_vram_reserved_gib":1.3,"peak_vram_allocated_gib":0.98,"peak_rss_gib":1.96,"excerpt_start_s":2.17,"excerpts":{"mix":"excerpts-human/overlord-dialogue.mix.wav","background":"excerpts-human/overlord-dialogue.background.wav"}},"overlord-fight":{"audio_seconds":30.016,"cues":5,"cue_seconds":9.68,"mix_speech_in_cues":0.7820247933884301,"voice_leakage":0.0,"rms_ratio_db":-5.674068960464201,"music_effects_loss_db":-19.06193528311369,"leakage_floor":0.0,"voice_rms_in_cues_db":-1.7156846140005209,"si_sdr_voice_db":null,"si_sdr_background_db":null,"speech_in_background_db":null,"stems":{"background":{"rms_in_cues_db":-5.674068960464201,"leakage":0.0},"music":{"rms_in_cues_db":-8.429995665236081,"leakage":0.0},"effects":{"rms_in_cues_db":-13.767776461871232,"leakage":0.20454545454545456}},"wall_seconds":18.1,"extract_seconds":0.1,"model_seconds":16.92,"mix_seconds":0.05,"peak_vram_reserved_gib":1.3,"peak_vram_allocated_gib":0.98,"peak_rss_gib":2.11,"excerpt_start_s":0.28,"excerpts":{"mix":"excerpts-human/overlord-fight.mix.wav","background":"excerpts-human/overlord-fight.background.wav"}},"overlord-music":{"audio_seconds":45.013,"cues":11,"cue_seconds":41.26,"mix_speech_in_cues":0.5455647115850701,"voice_leakage":0.18928744546776535,"rms_ratio_db":-0.3898253282816419,"music_effects_loss_db":-19.95514718426499,"leakage_floor":0.023978685612788594,"voice_rms_in_cues_db":-15.655936896900435,"si_sdr_voice_db":null,"si_sdr_background_db":null,"speech_in_background_db":null,"stems":{"background":{"rms_in_cues_db":-0.3898253282816419,"leakage":0.18928744546776535},"music":{"rms_in_cues_db":-0.40327136187635604,"leakage":0.18928744546776535},"effects":{"rms_in_cues_db":-41.11658802853968,"leakage":0.0}},"wall_seconds":22.23,"extract_seconds":0.11,"model_seconds":21.0,"mix_seconds":0.07,"peak_vram_reserved_gib":1.3,"peak_vram_allocated_gib":0.98,"peak_rss_gib":2.2,"excerpt_start_s":2.68,"excerpts":{"mix":"excerpts-human/overlord-music.mix.wav","background":"excerpts-human/overlord-music.background.wav"}},"overlord-quiet":{"audio_seconds":32.0,"cues":10,"cue_seconds":16.41,"mix_speech_in_cues":0.6599634369287021,"voice_leakage":0.0,"rms_ratio_db":-10.471072338153773,"music_effects_loss_db":-5.410694624948174,"leakage_floor":0.057729313662604156,"voice_rms_in_cues_db":-0.928120950527942,"si_sdr_voice_db":null,"si_sdr_background_db":null,"speech_in_background_db":null,"stems":{"background":{"rms_in_cues_db":-10.471072338153773,"leakage":0.0},"music":{"rms_in_cues_db":-10.568664622643901,"leakage":0.0},"effects":{"rms_in_cues_db":-31.243388350921173,"leakage":0.0}},"wall_seconds":18.78,"extract_seconds":0.1,"model_seconds":17.6,"mix_seconds":0.05,"peak_vram_reserved_gib":1.3,"peak_vram_allocated_gib":0.98,"peak_rss_gib":2.12,"excerpt_start_s":1.34,"excerpts":{"mix":"excerpts-human/overlord-quiet.mix.wav","background":"excerpts-human/overlord-quiet.background.wav"}}},"total":{"clips":4,"audio_seconds":140.03199999999998,"cues":33,"mix_speech_in_cues":0.698501138701357,"stems":{"background":{"rms_in_cues_db":-7.646258029702992,"leakage":0.04732186136694134},"music":{"rms_in_cues_db":-8.385511242954458,"leakage":0.04732186136694134},"effects":{"rms_in_cues_db":-31.70919657358413,"leakage":0.05113636363636364}},"voice_leakage":0.04732186136694134,"rms_ratio_db":-7.646258029702992,"music_effects_loss_db":-12.860360539388038,"leakage_floor":0.03402074114937031,"voice_rms_in_cues_db":-4.633919676456857,"si_sdr_voice_db":null,"si_sdr_background_db":null,"speech_in_background_db":null,"wall_seconds":77.92,"peak_vram_reserved_gib":1.3,"peak_vram_allocated_gib":0.98,"peak_rss_gib":2.2}},"skipped":{},"failed":{}}
===== END REPORT =====

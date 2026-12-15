===== PEWPEW BENCH REPORT =====
status: ok
mode: separation quality (BandIt Plus worker of the pipeline step; metrics with Silero VAD on the CPU)
separation: extra rocm, parts of 300 s with 5 s overlap, language ja
commit: 591ef9f-dirty
modified: benchmarks/clips/overlord-ranges.json
date: 2026-12-15T02:35:19+01:00
GPU: AMD Radeon RX 9070, VRAM 15.9 GiB
CPU: Intel(R) Core(TM) i5-14600KF, cores 14 physical / 20 logical, RAM 62.3 GiB
OS: Linux 7.3.8-1-cachyos

human reference clips (cues timed by people, offset checked; not part of the TOTAL above)
scored on the human-timed cues of the named clips only, apart from the other clips; the same columns as above; audio of these clips: excerpts-human/ and stems-human/ next to the result file (git-ignored, never committed)
clip               audio s  cues  leakage  mix_speech  RMS in cues dB  loss out of cues dB  leak_floor  voice_dB  wall s  peak VRAM GiB  peak RSS GiB
overlord-dialogue     33.0     7    0.262       0.806           -11.5                -10.3       0.137      -1.1    17.9           0.97          1.95
overlord-fight        30.0     5    0.074       0.782            -5.5                -20.5       0.004      -1.8    17.3           0.97          2.08
overlord-music        45.0    11    0.546       0.546            -0.0                -39.5       0.184     -47.9    21.2           0.97          2.16
overlord-quiet        32.0    10    0.473       0.660            -3.7                 -7.5       0.413      -4.8    17.7           0.97          2.08
HUMAN TOTAL          140.0    33    0.339       0.699            -5.2                -19.5       0.184     -13.9    74.1           0.97          2.16

clip                     stem  RMS in cues dB  leakage
overlord-dialogue  background           -11.5    0.262
overlord-dialogue       music           -11.8    0.262
overlord-dialogue     effects           -28.8    0.000
overlord-fight     background            -5.5    0.074
overlord-fight          music           -10.5    0.000
overlord-fight        effects            -8.7    0.126
overlord-music     background            -0.0    0.546
overlord-music          music            -0.1    0.577
overlord-music        effects           -23.1    0.000
overlord-quiet     background            -3.7    0.473
overlord-quiet          music            -7.6    0.320
overlord-quiet        effects            -6.8    0.000
HUMAN TOTAL        background            -5.2    0.339
HUMAN TOTAL             music            -7.5    0.290
HUMAN TOTAL           effects           -16.8    0.032

Results: benchmarks/results/separation/20261215T013354Z/result.json

result JSON (one line):
{"timestamp":"2026-12-15T01:33:54+00:00","mode":"separation","settings":{"separation_extra":"rocm","language":"ja","part_seconds":300.0,"overlap_seconds":5.0,"excerpt_seconds":20.0,"seam_part_seconds":45.0,"seam_overlap_seconds":5.0,"seam_window_seconds":2.5},"system":{"commit":"591ef9f-dirty","modified":"benchmarks/clips/overlord-ranges.json","date":"2026-12-15T02:35:19+01:00","gpu":"AMD Radeon RX 9070","vram_total":"15.9 GiB","torch":"2.15.0+rocm7.14","torch_hip":"7.14.60850","torch_cuda":"none","rocm":"10.2.0","env":"none","cpu_model":"Intel(R) Core(TM) i5-14600KF","cpu_cores":"14 physical / 20 logical","ram_total":"62.3 GiB","os":"Linux 7.3.8-1-cachyos","ollama":"unknown"},"clips":{},"total":null,"human_reference":{"note":"scored on the human-timed cues of the named clips only, apart from the other clips; the same columns as above; audio of these clips: excerpts-human/ and stems-human/ next to the result file (git-ignored, never committed)","clips":{"overlord-dialogue":{"audio_seconds":33.003,"cues":7,"cue_seconds":18.29,"mix_speech_in_cues":0.8064516129032256,"voice_leakage":0.26189174412247107,"rms_ratio_db":-11.542112530780162,"music_effects_loss_db":-10.311227325297772,"leakage_floor":0.13661710037174726,"voice_rms_in_cues_db":-1.0627739429689247,"si_sdr_voice_db":null,"si_sdr_background_db":null,"speech_in_background_db":null,"stems":{"background":{"rms_in_cues_db":-11.542112530780162,"leakage":0.26189174412247107},"music":{"rms_in_cues_db":-11.793542967125212,"leakage":0.26189174412247107},"effects":{"rms_in_cues_db":-28.816222598172434,"leakage":0.0}},"wall_seconds":17.88,"extract_seconds":0.11,"model_seconds":16.83,"mix_seconds":0.05,"peak_vram_reserved_gib":0.97,"peak_vram_allocated_gib":0.71,"peak_rss_gib":1.95,"excerpt_start_s":2.17,"excerpts":{"mix":"excerpts-human/overlord-dialogue.mix.wav","background":"excerpts-human/overlord-dialogue.background.wav"}},"overlord-fight":{"audio_seconds":30.016,"cues":5,"cue_seconds":9.68,"mix_speech_in_cues":0.7820247933884301,"voice_leakage":0.0743801652892562,"rms_ratio_db":-5.45285841770329,"music_effects_loss_db":-20.511178629722263,"leakage_floor":0.003933912938760082,"voice_rms_in_cues_db":-1.8033269287291298,"si_sdr_voice_db":null,"si_sdr_background_db":null,"speech_in_background_db":null,"stems":{"background":{"rms_in_cues_db":-5.45285841770329,"leakage":0.0743801652892562},"music":{"rms_in_cues_db":-10.485915366201414,"leakage":0.0},"effects":{"rms_in_cues_db":-8.707979592265367,"leakage":0.12603305785123936}},"wall_seconds":17.26,"extract_seconds":0.11,"model_seconds":16.05,"mix_seconds":0.05,"peak_vram_reserved_gib":0.97,"peak_vram_allocated_gib":0.71,"peak_rss_gib":2.08,"excerpt_start_s":0.28,"excerpts":{"mix":"excerpts-human/overlord-fight.mix.wav","background":"excerpts-human/overlord-fight.background.wav"}},"overlord-music":{"audio_seconds":45.013,"cues":11,"cue_seconds":41.26,"mix_speech_in_cues":0.5455647115850701,"voice_leakage":0.5455647115850701,"rms_ratio_db":-0.008334913529354572,"music_effects_loss_db":-39.492698461650605,"leakage_floor":0.18383658969804628,"voice_rms_in_cues_db":-47.93826841741853,"si_sdr_voice_db":null,"si_sdr_background_db":null,"speech_in_background_db":null,"stems":{"background":{"rms_in_cues_db":-0.008334913529354572,"leakage":0.5455647115850701},"music":{"rms_in_cues_db":-0.1470408032321156,"leakage":0.5770722249151722},"effects":{"rms_in_cues_db":-23.06210621575658,"leakage":0.0}},"wall_seconds":21.21,"extract_seconds":0.11,"model_seconds":19.96,"mix_seconds":0.08,"peak_vram_reserved_gib":0.97,"peak_vram_allocated_gib":0.71,"peak_rss_gib":2.16,"excerpt_start_s":2.68,"excerpts":{"mix":"excerpts-human/overlord-music.mix.wav","background":"excerpts-human/overlord-music.background.wav"}},"overlord-quiet":{"audio_seconds":32.0,"cues":10,"cue_seconds":16.41,"mix_speech_in_cues":0.6599634369287021,"voice_leakage":0.472882388787325,"rms_ratio_db":-3.720542924898864,"music_effects_loss_db":-7.548287352532905,"leakage_floor":0.4130853110968569,"voice_rms_in_cues_db":-4.819626569063188,"si_sdr_voice_db":null,"si_sdr_background_db":null,"speech_in_background_db":null,"stems":{"background":{"rms_in_cues_db":-3.720542924898864,"leakage":0.472882388787325},"music":{"rms_in_cues_db":-7.60302619246581,"leakage":0.3199268738574044},"effects":{"rms_in_cues_db":-6.771470063863935,"leakage":0.0}},"wall_seconds":17.73,"extract_seconds":0.11,"model_seconds":16.54,"mix_seconds":0.05,"peak_vram_reserved_gib":0.97,"peak_vram_allocated_gib":0.71,"peak_rss_gib":2.08,"excerpt_start_s":1.34,"excerpts":{"mix":"excerpts-human/overlord-quiet.mix.wav","background":"excerpts-human/overlord-quiet.background.wav"}}},"total":{"clips":4,"audio_seconds":140.03199999999998,"cues":33,"mix_speech_in_cues":0.698501138701357,"stems":{"background":{"rms_in_cues_db":-5.180962196727918,"leakage":0.3386797524460306},"music":{"rms_in_cues_db":-7.507381332256138,"leakage":0.28972271072376193},"effects":{"rms_in_cues_db":-16.83944461751458,"leakage":0.03150826446280984}},"voice_leakage":0.3386797524460306,"rms_ratio_db":-5.180962196727918,"music_effects_loss_db":-19.465847942300886,"leakage_floor":0.18436822852635265,"voice_rms_in_cues_db":-13.905998964544942,"si_sdr_voice_db":null,"si_sdr_background_db":null,"speech_in_background_db":null,"wall_seconds":74.08,"peak_vram_reserved_gib":0.97,"peak_vram_allocated_gib":0.71,"peak_rss_gib":2.16}},"skipped":{},"failed":{}}
===== END REPORT =====

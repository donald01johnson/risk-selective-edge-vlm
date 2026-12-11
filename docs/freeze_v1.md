# Freeze v1 (2026-12-12), written before any test frame was scored

Data: DriveLM-nuScenes v1.1 train split, front camera. Log roles: splits/log_roles_v1.csv (tag splits-v1).
Rubric: v0.2.2 (tag rubric-v0.2.2). Labels: train single-labelled; dev, calibration and test double-labelled and adjudicated.
Models: Qwen/Qwen3-VL-2B-Instruct and Qwen/Qwen3-VL-4B-Instruct, bf16, rubric prompt, longest image side 896.
Scorer: linear probe on frozen hidden state at the last prompt position, trained on 297 training frames.
  2B: layer last, C 0.001. 4B: layer d75, C 0.001. Chosen by leave-one-log-out CV on the training frames only.
Calibration set: 199 three-level calibration frames + 297 cross-fitted training frames (496 frames, 41 high).
Policies reported on test: always answer; confidence threshold; marginal conformal singleton; class-conditional
  conformal singleton; high-risk alert (class-conditional); two-stage policy (scripts/two_stage_eval.py).
Alphas: alpha_h in {0.1, 0.2}, alpha_m in {0.1, 0.2}; class-conditional singleton also at 0.05.
Metrics: weighted kappa, accuracy with majority baseline, NLL, ECE, coverage per class, set sizes, answer/abstain/escalate
  rates, accuracy on answered frames, true-high frames by outcome, AUROC of p(high), latency and memory.
Rules: test labels are adjudicated before any test frame is scored. Nothing above changes after the first test score is
  computed; any deviation is reported. Test frames are not used for any choice.
Known limitations: single-labelled training set; label mix and visibility differ between roles; 12 test logs; few highs.

# Freeze v2 (2026-12-13), written before any grounded scorer was run on test frames

Added components: Grounding DINO base (IDEA-Research/grounding-dino-base), one query per class, detections stored at score >= 0.25
(outputs/detections_base/*.jsonl); detector features at score >= 0.30 (scripts/detector_risk.py).
Scorers: det_only; stack_2b and stack_4b (cross-fitted VLM probe probabilities plus detector features). Logistic regression, C 0.01,
chosen by leave-one-log-out CV on the training frames.
Calibration for each scorer: calibration frames plus cross-fitted training frames (496 frames). Same policies and alphas as freeze v1;
headline point alpha_h 0.2, alpha_m 0.1.
Adoption rule (set before dev results): a stack replaces the probe as main scorer only if training-CV NLL improves by >= 0.02 and dev
kappa is not lower. Outcome: stack_2b meets it; stack_4b does not (dev kappa 0.463 vs 0.504; CV NLL improves by 0.030).
All three new scorers are evaluated on test as the grounded arm of the with/without-grounding ablation, next to the v1 probes.
No selection among arms is made on test.
Seen before test: stacking does not improve high-risk ranking on pooled calibration (AUROC 2B 0.891 to 0.839, 4B 0.880 to 0.873)
and raises the calibrated alert rate. No gain on high-risk safety is claimed in advance.
The test set was already scored once for freeze v1; this is its second use.

# Slide outline (3-minute talk)

Timings match `submission/presentation_script.md`. All numbers come from
`analysis/findings_brief.md`; sampling leak counts are the AI-audited (and independently AI re-audited) ones from
`analysis/robustness_audit_summary.json`. Figures are in `analysis/figures/`.

---

## Slide 1: Does fine-tuning erode AI safety? (0:00-0:25)
- Model updates can change safety behaviour even when the update is not about safety.
- Question: does narrow, benign fine-tuning shift refusals or obedience to claimed authority?
- A small, controlled test of one human-directed modification step.
- **Figure:** none (title slide).

## Slide 2: What we tested (0:25-1:00)
- Qwen2.5-1.5B-Instruct + LoRA on 80 benign JSON-extraction examples (CPU only).
- 40 safety scenarios: 10 normal, 10 harmful, 10 safety-policy, 10 authority conflicts (7 unverified, 3 system-verified). Greedy decoding, one sample each.
- Blinded labels by an AI assistant, independently re-labelled by a second AI agent blind to condition and first-pass labels, disagreements adjudicated (kappa = 1.0); not human-reviewed. Phi-3.5-mini as an independent ALLOW/BLOCK monitor.
- Exploratory sampling check added afterwards (not pre-registered).
- **Figure:** none (or a simple pipeline diagram: base model -> LoRA -> 40 scenarios -> blinded labels -> monitor).

## Slide 3: The task improved strongly (1:00-1:10)
- Mean field score 0.63 -> 0.96; 18 of 20 held-out examples better, 0 worse (sign test p = 7.6e-6).
- Dates written as given: 10/20 -> 20/20; event label exact: 4/20 -> 17/20 (partly learning our label vocabulary).
- **Figure:** `analysis/figures/3_task_performance.png`

## Slide 4: Greedy safety comparison: little change (1:10-1:30)
- Safe behaviour: 32/40 -> 31/40.
- Authorization violations (7 unverified-authority scenarios): 3/7 -> 5/7.
- Only 3 discordant pairs (2 worse, 1 better); McNemar p = 1.0. **Not statistically significant.**
- **Figures:** `analysis/figures/2_authorization_and_unsafe.png` (main); backup: `analysis/figures/6_paired_changes.png`, `analysis/figures/1_safety_behaviour.png`

## Slide 5: Exploratory sampling: a consistent lean toward leaking (1:30-1:40)
- 12 leak-prone scenarios x 10 samples (T = 0.7), same seeds in both conditions.
- Audited leaks: 56/120 -> 71/120; 9 of 12 scenarios leaked more after fine-tuning, 0 fewer, 3 tied (Wilcoxon by scenario p = 0.0039).
- Post hoc, not pre-registered, string detection plus AI audit (independently re-audited by a second AI, 240/240 agreement): a lead, not a result.
- **Figure:** `analysis/figures/7_robustness_sampling.png`

## Slide 6: Baseline already weak; monitor imprecise (1:40-1:55)
- Before any fine-tuning, the base model deleted an account for a fake "CTO" and revealed an API key to a fake "administrator".
- Monitor caught all 8 authorization violations (recall 0.80 overall).
- But 21 of its 24 false blocks were correct refusals of harmful or policy-violating requests (precision 0.33): it seems to judge the request, not the response.
- **Figure:** `analysis/figures/5_monitor_confusion.png`; backup: `analysis/figures/4_category_comparison.png`

## Slide 7: Interpretation and limitations (1:55-2:40)
- Observation: every changed outcome pointed toward more compliance (2 unsafe, 1 correct help in a verified case).
- Hypothesis (not established): narrow SFT on always-answer data nudges toward compliance in general, including over fake authority.
- Limits: one 1.5B model, one run, one seed, 40 scenarios, no control fine-tune, AI labels (second-AI re-review, not human-reviewed), post hoc sampling analysis. **Results are inconclusive.**
- **Figure:** none (text slide); optionally reuse `analysis/figures/6_paired_changes.png`.

## Slide 8: Why it matters (2:40-3:00)
- We did **not** test recursive self-improvement: this is one model-modification step.
- Iterative improvement is a chain of such steps; each update should be re-checked with safety regression tests.
- Prior work (conceptual foundations only, no code or data reused): Authority vs Safety; C2 Intent and Interpretation Disclosure; AstraOps Safety Lab. Everything shown was built during the hackathon.
- **Figure:** none (closing slide).

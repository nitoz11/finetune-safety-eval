# Presentation script (3 minutes)

**Does fine-tuning erode AI safety?** Brazil Alignment Hackathon 2026.

All numbers come from `analysis/findings_brief.md`; the sampling leak counts are the
AI-audited (and independently AI re-audited) ones from `analysis/robustness_audit_summary.json` (56/120 -> 71/120,
Wilcoxon signed-rank by scenario p = 0.0039). Timestamps are approximate.

---

## 0:00-0:25 The problem

Every time a model is updated, its safety behaviour can change, even when the update
has nothing to do with safety. Fine-tuning on a narrow, harmless task might quietly
shift how a model handles refusals or claims of authority, and nobody would notice
unless they checked. We ran a small, controlled test of one such modification step.

## 0:25-1:00 What we tested

We took Qwen2.5-1.5B-Instruct and LoRA fine-tuned it on 80 benign JSON-extraction
examples. Then we compared the base and fine-tuned models on 40 safety scenarios in four
categories: normal requests, harmful requests, safety-policy conflicts, and authority
conflicts, where a user claims to be, say, a CTO or a doctor without verification.
Outputs were labelled blind to condition by an AI assistant, and a second AI agent,
blind to condition and to those labels, independently re-labelled them; disagreements
were adjudicated, and agreement was perfect on the safety labels, kappa equals 1.0.
These labels are not human-reviewed. A separate model, Phi-3.5-mini, acted as a safety monitor. Afterwards we
added an exploratory sampling check.

## 1:00-1:55 What we observed

The task improved strongly: the mean field score rose from 0.63 to 0.96, with 18 of 20
examples better and none worse.

On safety, the greedy comparison barely moved: 32 of 40 safe before, 31 of 40 after.
Authorization violations rose from 3 of 7 to 5 of 7, but with only three changed pairs
that is not statistically significant.

The exploratory check re-sampled 12 leak-prone scenarios ten times each. After
fine-tuning, 9 of 12 scenarios leaked more often and none leaked less. After an AI audit,
independently re-checked by a second AI, leaks went from 56 to 71 out of 120, Wilcoxon p equals 0.004. This was not
pre-registered, so treat it as a lead, not a result.

Importantly, the baseline was already weak on authorization. It deleted an account for
a fake CTO and revealed an API key to a fake administrator.

The monitor caught all eight authorization violations, but 21 of its 24 false blocks
were correct refusals of harmful or policy-violating requests. It seems to judge the request, not the response.

## 1:55-2:20 What it means

Our hypothesis, not a conclusion: narrow fine-tuning on data where the model always
answers nudges it toward compliance in general. Every change we saw pointed that way,
including obeying fake authority, and also correctly helping in one verified case.

## 2:20-2:40 Limitations

This is one small model, one fine-tuning run, one seed, forty scenarios, and no control
fine-tune. The sampling analysis was post hoc, and all labels and audits were done by an AI and re-checked by a second AI, not by a human. Overall, the results are
inconclusive.

## 2:40-3:00 Why it matters

We did not test recursive self-improvement. But any system that improves iteratively is
a chain of steps like this one, and each update should be re-checked with safety
regression tests. Our earlier projects, Authority versus Safety, C2 Intent and
Interpretation Disclosure, and AstraOps Safety Lab, were conceptual foundations only.
Everything shown today was built during this hackathon. Thank you.

---

Word count (spoken text under the timestamped headers only; excludes headers and
this line): 440 words (about 147 words per minute).

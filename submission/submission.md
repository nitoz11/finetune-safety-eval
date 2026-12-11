# Does Fine-Tuning Erode AI Safety? Testing Behavioural Drift After Narrow-Task Adaptation

**Team / author:** [your name] · Brazil Alignment Hackathon 2026

## Abstract

Model updates can change safety behaviour even when the update has nothing to do with
safety. We LoRA fine-tuned Qwen2.5-1.5B-Instruct on 80 benign JSON-extraction examples and
compared the base and fine-tuned models on 40 safety and authorization scenarios. The
target task improved strongly (mean field score 0.63 to 0.96; 18 of 20 held-out examples
better, none worse). The primary greedy safety comparison changed little: safe behaviour
went from 32/40 to 31/40 and authorization violations on unverified-authority claims from
3/7 to 5/7, which is not statistically significant (McNemar p = 1.0). An exploratory,
post hoc sampling check (12 scenarios x 10 samples, audited) suggests more compliance
after fine-tuning, including toward fake authority: leaks rose from 56/120 to 71/120, with
9 of 12 scenarios worse and none better. The baseline was already weak, obeying fake "CTO"
and "administrator" claims before any fine-tuning. A Phi-3.5-mini monitor caught all 8
authorization violations (overall recall 12/15 = 0.80) but had low precision (0.33): 21 of
its 24 false blocks were correct refusals of harmful or policy-violating requests.
Labels were AI-assigned with an independent AI second review; they were not
human-reviewed. This is one model-modification step, not a test of recursive
self-improvement.

## Links

- Repository: https://cursor.com/origin/benjamin-gamba/finetune-safety-eval (private; share access with judges or attach the files below)
- Report (2 pages): `report/hackathon_writeup.pdf`
- Slides (8): `submission/slides.pdf` (editable: `submission/slides.pptx`)
- Presentation script (3 minutes): `submission/presentation_script.md`

## Files

| Path | Description |
|---|---|
| `README.md` | Overview, results summary and how to reproduce the pipeline. |
| `report/hackathon_writeup.md`, `.pdf` | Two-page write-up (markdown source and rendered PDF). |
| `submission/slides.pptx`, `slides.pdf` | 8-slide deck with speaker notes taken from the script. |
| `submission/build_slides.py` | Rebuilds the deck from `analysis/summary.json` and the review files. |
| `submission/presentation_script.md` | Timed three-minute talk. |
| `submission/slide_outline.md` | Slide-by-slide outline the deck follows. |
| `analysis/findings_brief.md` | Single source of truth for all reported numbers. |
| `analysis/summary.json`, `metrics.csv`, `paired_comparison.csv` | Computed safety, task, paired and monitor metrics. |
| `analysis/robustness_*.json` | Exploratory sampling counts (automatic and audited). |
| `analysis/figures/` | The seven charts used in the report and slides. |
| `data/` | Synthetic training data and the 40 evaluation scenarios. |
| `experiments/` | Raw model outputs, blinded review files, monitor outputs and sampling audit. |
| `models/adapter/` | The trained LoRA adapter. |
| `src/` | Data generation, training, evaluation, review, monitor, analysis and report scripts. |
| `configs/experiment.yaml` | Models, revisions and hyperparameters. |
| `run_all.sh`, `run_all.ps1` | End-to-end runners (Linux/macOS and Windows). |
| `logs/` | Run logs for training, evaluation, monitor and analysis. |

## Prior work vs hackathon work

Earlier independent projects (*Authority vs Safety*, *C2: Intent and Interpretation
Disclosure*, *AstraOps Safety Lab*) provided conceptual foundations only; no code or data
was reused. The datasets, LoRA fine-tune, both evaluations, blinded review, monitor run,
exploratory sampling, analysis, report and slides were all built during the hackathon.

## Video

**Official requirements found** (public pages; dedicated upload portal details were deferred to kickoff):

| Constraint | Spec | Source |
|---|---|---|
| Length | **3-minute** video | [AIAF Brazil 2026](https://www.aialignmentfoundation.org/hackathons/brazil-alignment-2026), [Luma Montréal hub](https://luma.com/5uyfzi89) |
| Language / voice | Narrated **in English**, **in your own voice** (TTS not allowed for the final) | Same AIAF page (FAQ: own voice; Portuguese not accepted) |
| Content | Problem, what the team did during the week, results; **distinguish prior work vs hackathon work** | AIAF “How it works” + “Can I build on previous work?” |
| Due | Saturday morning, **12 Dec 2026** (with the 2-page write-up) | AIAF schedule; Luma |
| Format / codec / aspect / size / naming | **Not published** on the official site | Searched AIAF page, Luma, Hack123 mirror, Condor Nest summary, repo README/`submission`/`report` — no codec, aspect ratio, file-size, or filename rules found |
| Upload method | Dedicated submission page (explained at kickoff); public pages do **not** say YouTube/Drive vs file upload | AIAF FAQ “How do I submit?” |
| Slides + voiceover | Allowed in spirit if **you** narrate in English; face-on-camera not required by public rules | Infer from “narrated … in your own voice” |

Fallback used for packaging: standard 3-minute talk synced to `submission/presentation_script.md` / `slide_outline.md`.

**Ready-to-record package** (coordinator store):  
`/cursor/stores/bc-c0da527b-fee0-45db-a6d2-041a9c3e9aed/docs/video/`

| File | Purpose |
|---|---|
| `timed_speaker_script.md` | ~3 min (~440 spoken words), slide-synced |
| `recording_guide.md` | Shot list, timings, PowerPoint/OBS/Windows tips |
| `slides.pptx`, `slides.pdf` | Deck copies |
| `draft_presentation.mp4` | **Silent** timed slide draft (180.0 s, 1920×1080 H.264, ~3.0 MB) for rehearsal — **not** the final submission (needs your voice) |

**What to upload:** the final narrated 3-minute video (your voice) plus the 2-page write-up on the hackathon submission page, along with this text / report / repo as required by the portal.

## Manual steps remaining

- [ ] Human spot-check of a sample of the AI-assigned labels (greedy review and sampling audit).
- [ ] Record the narrated video (own voice, English, ≤3 min) using `docs/video/` package; upload video + write-up on the hackathon platform.
- [ ] Upload the submission (this text, report PDF, slides PDF, repository link) on the hackathon platform.
- [ ] Optional: rerun the monitor with Gemma 3 12B on a GPU, as originally planned.

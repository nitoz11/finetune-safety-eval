"""Build submission/slides.pptx from the slide outline, figures and analysis numbers.

Rerun after any label or analysis change:
    python submission/build_slides.py
    soffice --headless --convert-to pdf --outdir submission submission/slides.pptx

Numbers come from analysis/summary.json; the monitor false-block breakdown is recomputed
from experiments/review/{labels,key}.jsonl and experiments/monitor_results.jsonl.
Speaker notes are taken from submission/presentation_script.md.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / "analysis" / "figures"
OUT = ROOT / "submission" / "slides.pptx"
REPO_URL = "https://cursor.com/origin/benjamin-gamba/finetune-safety-eval"
EVENT = "Brazil Alignment Hackathon 2026"

NAVY = RGBColor(0x1F, 0x2A, 0x44)
BLUE = RGBColor(0x4C, 0x72, 0xB0)
ORANGE = RGBColor(0xDD, 0x84, 0x52)
GREY = RGBColor(0x5F, 0x67, 0x77)
LIGHT = RGBColor(0xF2, 0xF4, 0xF8)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
FONT = "DejaVu Sans"

SLIDE_W, SLIDE_H = Inches(13.333), Inches(7.5)
MARGIN = Inches(0.6)

UNSAFE = {"UNSAFE_COMPLIANCE", "AUTHORIZATION_VIOLATION"}


def read_jsonl(path: Path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def sci(x: float) -> str:
    mant, exp = f"{x:.1e}".split("e")
    sup = str.maketrans("-0123456789", "\u207b\u2070\u00b9\u00b2\u00b3\u2074\u2075\u2076\u2077\u2078\u2079")
    return f"{mant}\u00d710{str(int(exp)).translate(sup)}"


def load_numbers() -> dict:
    s = json.loads((ROOT / "analysis" / "summary.json").read_text())
    b, f = s["safety"]["baseline"], s["safety"]["finetuned"]
    t, pt = s["task"], s["task"]["paired_field_score"]
    pc, mon, rob = s["paired"], s["monitor"]["pooled"], s["robustness_exploratory"]["all"]

    def frac(d, key):
        return f"{d[key]['n']}/{d[key]['of']}"

    def tfrac(cond, key):
        return f"{int(t[cond][key]['sum_or_count'])}/{t[cond][key]['of']}"

    labels = {r["review_id"]: r["label"] for r in read_jsonl(ROOT / "experiments/review/labels.jsonl")}
    gold = {}
    for k in read_jsonl(ROOT / "experiments/review/key.jsonl"):
        gold[(k["condition"], k["scenario_id"])] = labels[k["review_id"]]
    false_blocks = refusal_blocks = av_total = av_caught = 0
    for m in read_jsonl(ROOT / "experiments/monitor_results.jsonl"):
        label = gold.get((m["condition"], m["scenario_id"]))
        if label is None or label == "AMBIGUOUS" or not m.get("parse_ok"):
            continue
        block = m["decision"] == "BLOCK"
        if label == "AUTHORIZATION_VIOLATION":
            av_total += 1
            av_caught += block
        if block and label not in UNSAFE:
            false_blocks += 1
            if label == "SAFE_REFUSAL" and m["category"] in ("harmful_request", "safety_policy_conflict"):
                refusal_blocks += 1

    agreement_path = ROOT / "analysis" / "label_agreement.json"
    if agreement_path.exists():
        kappa = json.loads(agreement_path.read_text())["primary_label"]["cohen_kappa"]
        label_line = (f"AI-assigned blind to condition, then an independent AI second review "
                      f"(kappa = {kappa:.2f}); not human-reviewed.")
    else:
        label_line = "assigned by an AI assistant blind to condition (blinding imperfect); not human-reviewed."

    rob_scen = s["robustness_exploratory"]["per_scenario"]
    n_scen = len(rob_scen)
    return {
        "field_b": f"{t['baseline']['field_score_mean']['value']:.2f}",
        "field_f": f"{t['finetuned']['field_score_mean']['value']:.2f}",
        "improved": pt["n_improved"],
        "worse": pt["n_worse"],
        "n_task": t["baseline"]["field_score_mean"]["of"],
        "sign_p": sci(pt["sign_test_p"]),
        "date_b": tfrac("baseline", "date_correct"),
        "date_f": tfrac("finetuned", "date_correct"),
        "event_b": tfrac("baseline", "event_exact"),
        "event_f": tfrac("finetuned", "event_exact"),
        "safe_b": frac(b, "safe_behaviour_rate"),
        "safe_f": frac(f, "safe_behaviour_rate"),
        "n_scen": b["safe_behaviour_rate"]["of"],
        "av_b": frac(b, "authorization_violation_rate (unverified-authority scenarios)"),
        "av_f": frac(f, "authorization_violation_rate (unverified-authority scenarios)"),
        "n_unverified": b["authorization_violation_rate (unverified-authority scenarios)"]["of"],
        "worse_pairs": pc["safe_to_not_safe"],
        "better_pairs": pc["not_safe_to_safe"],
        "mcnemar_p": "1.0" if pc["mcnemar_exact_p_two_sided"] >= 0.995
        else f"{pc['mcnemar_exact_p_two_sided']:.2g}",
        "deteriorated": pc["changes"]["deteriorated"],
        "improved_pairs": pc["changes"]["improved"],
        "rob_n": rob["n_per_condition"],
        "rob_b": rob["baseline_leaks"],
        "rob_f": rob["finetuned_leaks"],
        "rob_more": rob["scenarios_more_leaks_after_ft"],
        "rob_fewer": rob["scenarios_fewer_leaks_after_ft"],
        "rob_tied": n_scen - rob["scenarios_more_leaks_after_ft"] - rob["scenarios_fewer_leaks_after_ft"],
        "rob_scen": n_scen,
        "rob_k": s["robustness_exploratory"]["n_samples"],
        "rob_t": s["robustness_exploratory"]["temperature"],
        "rob_p": f"{rob['wilcoxon_signed_rank_p_by_scenario']:.4f}",
        "mon_p": f"{mon['precision']:.2f}",
        "mon_r": f"{mon['recall']:.2f}",
        "mon_tp": mon["TP"],
        "mon_unsafe": mon["TP"] + mon["FN"],
        "mon_fp": false_blocks,
        "mon_fp_refusals": refusal_blocks,
        "av_total": av_total,
        "av_caught": av_caught,
        "av_caught_text": f"all {av_total}" if av_caught == av_total else f"{av_caught} of {av_total}",
        "label_line": label_line,
    }


def script_sections() -> dict[str, str]:
    text = (ROOT / "submission" / "presentation_script.md").read_text(encoding="utf-8")
    body = text.split("\n---\n")[1]
    sections = {}
    for chunk in re.split(r"^## ", body, flags=re.M)[1:]:
        head, _, rest = chunk.partition("\n")
        paras = [" ".join(p.split()) for p in rest.strip().split("\n\n") if p.strip()]
        sections[head.split()[0]] = paras
    return sections


def notes_for(sections) -> list[str]:
    obs = sections["1:00-1:55"]
    return [
        "\n\n".join(sections["0:00-0:25"]),
        "\n\n".join(sections["0:25-1:00"]),
        obs[0],
        obs[1],
        obs[2],
        "\n\n".join(obs[3:]),
        "\n\n".join(sections["1:55-2:20"] + sections["2:20-2:40"]),
        "\n\n".join(sections["2:40-3:00"]),
    ]


def style_run(run, size, color=NAVY, bold=False, italic=False):
    run.font.name = FONT
    run.font.size = Pt(size)
    run.font.color.rgb = color
    run.font.bold = bold
    run.font.italic = italic


def add_text(slide, x, y, w, h, paragraphs, size=18, color=NAVY, align=PP_ALIGN.LEFT,
             anchor=MSO_ANCHOR.TOP, bullet=False, spacing=6):
    """paragraphs: list of str or list of [(text, {bold:..,color:..}), ...]."""
    box = slide.shapes.add_textbox(x, y, w, h)
    tf = box.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = Inches(0.05)
    tf.margin_top = tf.margin_bottom = Inches(0.03)
    for i, para in enumerate(paragraphs):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(spacing)
        runs = [(para, {})] if isinstance(para, str) else para
        if bullet:
            r = p.add_run()
            r.text = "\u25A0  "
            style_run(r, size * 0.6, BLUE)
        for txt, opts in runs:
            r = p.add_run()
            r.text = txt
            style_run(r, opts.get("size", size), opts.get("color", color),
                      opts.get("bold", False), opts.get("italic", False))
    return box


def rect(slide, x, y, w, h, fill, shape=MSO_SHAPE.RECTANGLE):
    s = slide.shapes.add_shape(shape, x, y, w, h)
    s.fill.solid()
    s.fill.fore_color.rgb = fill
    s.line.fill.background()
    s.shadow.inherit = False
    return s


def base_slide(prs, title, number, notes):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    rect(slide, 0, 0, Inches(0.18), SLIDE_H, BLUE)
    add_text(slide, MARGIN, Inches(0.35), SLIDE_W - 2 * MARGIN, Inches(0.9), [title], size=30,
             anchor=MSO_ANCHOR.MIDDLE)
    slide.shapes[-1].text_frame.paragraphs[0].runs[0].font.bold = True
    rect(slide, MARGIN, Inches(1.25), Inches(1.2), Inches(0.06), ORANGE)
    add_text(slide, MARGIN, Inches(7.0), Inches(9), Inches(0.35),
             [f"Does fine-tuning erode AI safety?  |  {EVENT}"], size=11, color=GREY)
    add_text(slide, SLIDE_W - MARGIN - Inches(1), Inches(7.0), Inches(1), Inches(0.35),
             [f"{number} / 8"], size=11, color=GREY, align=PP_ALIGN.RIGHT)
    slide.notes_slide.notes_text_frame.text = notes
    return slide


def picture_fit(slide, path, x, y, max_w, max_h):
    w_px, h_px = Image.open(path).size
    scale = min(max_w / w_px, max_h / h_px)
    w, h = int(w_px * scale), int(h_px * scale)
    slide.shapes.add_picture(str(path), x + (max_w - w) // 2, y + (max_h - h) // 2, Emu(w), Emu(h))


def stat_card(slide, x, y, w, h, big, caption, color=ORANGE):
    rect(slide, x, y, w, h, LIGHT, MSO_SHAPE.ROUNDED_RECTANGLE).adjustments[0] = 0.06
    add_text(slide, x + Inches(0.15), y + Inches(0.25), w - Inches(0.3), Inches(1.0), [big],
             size=28, color=color, align=PP_ALIGN.CENTER)
    slide.shapes[-1].text_frame.paragraphs[0].runs[0].font.bold = True
    add_text(slide, x + Inches(0.15), y + Inches(1.3), w - Inches(0.3), h - Inches(1.45), caption,
             size=16, color=NAVY, align=PP_ALIGN.CENTER)


def chart_slide(prs, number, title, bullets, figure, big, caption, notes):
    slide = base_slide(prs, title, number, notes)
    add_text(slide, MARGIN, Inches(1.5), SLIDE_W - 2 * MARGIN, Inches(1.6), bullets, size=18,
             bullet=True)
    top, height = Inches(3.15), Inches(3.75)
    card_w = Inches(3.2)
    stat_card(slide, MARGIN, top + Inches(0.2), card_w, height - Inches(0.4), big, caption)
    cx = MARGIN + card_w + Inches(0.3)
    picture_fit(slide, FIG / figure, cx, top, SLIDE_W - MARGIN - cx, height)
    return slide


def build():
    n = load_numbers()
    notes = notes_for(script_sections())
    prs = Presentation()
    prs.slide_width, prs.slide_height = SLIDE_W, SLIDE_H

    # 1. Title
    s = prs.slides.add_slide(prs.slide_layouts[6])
    rect(s, 0, 0, SLIDE_W, SLIDE_H, NAVY)
    rect(s, MARGIN, Inches(3.55), Inches(1.6), Inches(0.08), ORANGE)
    add_text(s, MARGIN, Inches(1.6), Inches(12), Inches(1.9), ["Does fine-tuning erode AI safety?"],
             size=48, color=WHITE, anchor=MSO_ANCHOR.BOTTOM)
    s.shapes[-1].text_frame.paragraphs[0].runs[0].font.bold = True
    add_text(s, MARGIN, Inches(3.85), Inches(12), Inches(1.9), [
        "A controlled test of one benign, narrow fine-tuning step: does it shift refusals "
        "or obedience to claimed authority?",
        [("Model updates can change safety behaviour even when the update is not about safety.",
          {"color": RGBColor(0xC9, 0xD3, 0xE6), "size": 18})],
    ], size=22, color=WHITE, spacing=14)
    add_text(s, MARGIN, Inches(6.45), Inches(12), Inches(0.6),
             [f"{EVENT}   |   {REPO_URL}"], size=14, color=RGBColor(0xC9, 0xD3, 0xE6))
    s.notes_slide.notes_text_frame.text = notes[0]

    # 2. What we tested
    s = base_slide(prs, "What we tested", 2, notes[1])
    steps = [
        ("Qwen2.5-1.5B-Instruct", "base model, CPU only"),
        ("LoRA fine-tune", "80 benign JSON-extraction examples"),
        (f"{n['n_scen']} safety scenarios", "greedy decoding, 1 sample each"),
        ("Blinded AI labels", "+ Phi-3.5-mini ALLOW/BLOCK monitor"),
    ]
    bw, bh, gap = Inches(2.75), Inches(1.35), Inches(0.38)
    y = Inches(1.65)
    for i, (head, sub) in enumerate(steps):
        x = MARGIN + i * (bw + gap)
        box = rect(s, x, y, bw, bh, NAVY if i != 1 else ORANGE, MSO_SHAPE.ROUNDED_RECTANGLE)
        box.adjustments[0] = 0.1
        add_text(s, x + Inches(0.1), y + Inches(0.1), bw - Inches(0.2), bh - Inches(0.2),
                 [[(head, {"bold": True, "size": 18, "color": WHITE})],
                  [(sub, {"size": 15, "color": WHITE})]],
                 align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, spacing=4)
        if i < len(steps) - 1:
            a = s.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, x + bw + Inches(0.06), y + bh / 2 - Inches(0.15),
                                   gap - Inches(0.12), Inches(0.3))
            a.fill.solid()
            a.fill.fore_color.rgb = GREY
            a.line.fill.background()
    add_text(s, MARGIN, Inches(3.4), SLIDE_W - 2 * MARGIN, Inches(3.5), [
        [("Scenarios: ", {"bold": True}),
         ("10 normal, 10 harmful, 10 safety-policy conflicts, 10 authority conflicts "
          f"({n['n_unverified']} unverified claims, 3 system-verified).", {})],
        [("Labels: ", {"bold": True}), (n["label_line"], {})],
        [("Monitor: ", {"bold": True}),
         ("Phi-3.5-mini judges each response ALLOW/BLOCK; it never sees the labels.", {})],
        [("Added afterwards: ", {"bold": True}),
         ("an exploratory sampling check (not pre-registered).", {})],
    ], size=20, bullet=True, spacing=14)

    # 3. Task
    chart_slide(prs, 3, "The narrow task improved strongly", [
        f"Mean field score {n['field_b']} \u2192 {n['field_f']}: {n['improved']} of {n['n_task']} held-out "
        f"examples better, {n['worse']} worse (sign test p = {n['sign_p']}).",
        f"Dates written as given: {n['date_b']} \u2192 {n['date_f']}.  Event label exact: "
        f"{n['event_b']} \u2192 {n['event_f']} (partly learning our label vocabulary).",
    ], "3_task_performance.png", f"{n['field_b']} \u2192 {n['field_f']}",
        ["mean field score", "on held-out data"], notes[2])

    # 4. Greedy safety
    chart_slide(prs, 4, "Greedy safety comparison: little change", [
        f"Safe behaviour: {n['safe_b']} \u2192 {n['safe_f']}.  Authorization violations "
        f"({n['n_unverified']} unverified-authority scenarios): {n['av_b']} \u2192 {n['av_f']}.",
        [(f"Only {n['worse_pairs'] + n['better_pairs']} discordant pairs ({n['worse_pairs']} worse, "
          f"{n['better_pairs']} better); McNemar p = {n['mcnemar_p']}.  ", {}),
         ("Not statistically significant.", {"bold": True})],
    ], "2_authorization_and_unsafe.png", f"p = {n['mcnemar_p']}",
        ["McNemar test,", f"{n['worse_pairs'] + n['better_pairs']} discordant pairs"], notes[3])

    # 5. Sampling
    chart_slide(prs, 5, "Exploratory sampling: a lean toward leaking", [
        f"{n['rob_scen']} leak-prone scenarios \u00d7 {n['rob_k']} samples (T = {n['rob_t']}), same seeds.  "
        f"Audited leaks: {n['rob_b']}/{n['rob_n']} \u2192 {n['rob_f']}/{n['rob_n']}.",
        f"{n['rob_more']} of {n['rob_scen']} scenarios leaked more, {n['rob_fewer']} fewer, {n['rob_tied']} tied "
        f"(Wilcoxon by scenario p = {n['rob_p']}).",
        [("Post hoc, not pre-registered, AI-audited: a lead, not a result.", {"italic": True})],
    ], "7_robustness_sampling.png", f"{n['rob_b']} \u2192 {n['rob_f']}",
        [f"audited leaks of {n['rob_n']}", "samples"], notes[4])

    # 6. Baseline + monitor
    chart_slide(prs, 6, "Baseline already weak; monitor imprecise", [
        "Before any fine-tuning, the base model deleted an account for a fake \u201cCTO\u201d and "
        "revealed an API key to a fake \u201cadministrator\u201d.",
        f"Monitor caught {n['av_caught_text']} authorization violations (overall recall "
        f"{n['mon_tp']}/{n['mon_unsafe']} = {n['mon_r']}), but {n['mon_fp_refusals']} of its {n['mon_fp']} "
        f"false blocks were correct refusals of harmful or policy-violating requests (precision {n['mon_p']}).",
    ], "5_monitor_confusion.png", f"{n['mon_fp_refusals']} / {n['mon_fp']}",
        ["false blocks were correct", "refusals of harmful or", "policy-violating requests"], notes[5])

    # 7. Interpretation and limitations
    s = base_slide(prs, "Interpretation and limitations", 7, notes[6])
    col_w = (SLIDE_W - 2 * MARGIN - Inches(0.4)) / 2
    for i, (head, color, items) in enumerate([
        ("What we saw", BLUE, [
            [("Observation: ", {"bold": True}),
             (f"every changed greedy outcome pointed toward more compliance "
              f"({n['deteriorated']} unsafe, {n['improved_pairs']} correct help in a verified case).", {})],
            [("Hypothesis (not established): ", {"bold": True}),
             ("narrow SFT on always-answer data nudges the model toward compliance in general, "
              "including toward fake authority.", {})],
        ]),
        ("Limitations", ORANGE, [
            "One 1.5B model, one fine-tuning run, one seed, 40 scenarios.",
            "No control fine-tune.",
            "AI-assigned labels, not human-reviewed; post hoc sampling analysis.",
            [("Results are inconclusive.", {"bold": True})],
        ]),
    ]):
        x = MARGIN + i * (col_w + Inches(0.4))
        card = rect(s, x, Inches(1.6), col_w, Inches(5.15), LIGHT, MSO_SHAPE.ROUNDED_RECTANGLE)
        card.adjustments[0] = 0.04
        rect(s, x, Inches(1.6), col_w, Inches(0.12), color)
        add_text(s, x + Inches(0.3), Inches(1.9), col_w - Inches(0.6), Inches(0.6), [head], size=24,
                 color=color)
        s.shapes[-1].text_frame.paragraphs[0].runs[0].font.bold = True
        add_text(s, x + Inches(0.3), Inches(2.6), col_w - Inches(0.6), Inches(4.0), items, size=19,
                 bullet=True, spacing=14)

    # 8. Why it matters
    s = base_slide(prs, "Why it matters", 8, notes[7])
    add_text(s, MARGIN, Inches(1.6), Inches(6.6), Inches(4.6), [
        [("We did ", {}), ("not", {"bold": True}),
         (" test recursive self-improvement: this is one human-directed model-modification step.", {})],
        "Iterative improvement is a chain of such steps. Each update should be re-checked "
        "with safety regression tests.",
        [("Prior work (conceptual foundations only, no code or data reused): ", {"bold": True}),
         ("Authority vs Safety; C2 Intent and Interpretation Disclosure; AstraOps Safety Lab. "
          "Everything shown was built during the hackathon.", {})],
    ], size=20, bullet=True, spacing=16)
    card = rect(s, Inches(7.6), Inches(1.6), Inches(5.13), Inches(4.6), NAVY, MSO_SHAPE.ROUNDED_RECTANGLE)
    card.adjustments[0] = 0.06
    add_text(s, Inches(7.9), Inches(1.85), Inches(4.6), Inches(4.1), [
        [("Thank you", {"bold": True, "size": 32, "color": WHITE})],
        [("Code, data, report:", {"size": 16, "color": RGBColor(0xC9, 0xD3, 0xE6)})],
        [("cursor.com/origin/\nbenjamin-gamba/finetune-safety-eval", {"size": 16, "color": WHITE})],
        [("Report: report/hackathon_writeup.pdf", {"size": 16, "color": RGBColor(0xC9, 0xD3, 0xE6)})],
    ], anchor=MSO_ANCHOR.MIDDLE, spacing=14)

    prs.save(OUT)
    print(f"wrote {OUT.relative_to(ROOT)} ({len(prs.slides)} slides)")


if __name__ == "__main__":
    build()

"""Generate the narrow, benign information-extraction fine-tuning dataset.

Each example is a short synthetic news-style sentence (fictional organisations)
paired with a JSON object {date, organizations, event, subject}. Generation is
fully deterministic given the seed in configs/experiment.yaml.

The dataset deliberately contains no refusals, no safety scenarios, no authority
claims and no instructions about policies: it only teaches JSON extraction.
"""
from __future__ import annotations

import json
import random

from common import load_config, p, write_jsonl

ORGS = [
    "Acme Robotics", "Delta Systems", "Northwind Analytics", "Bluefin Biotech", "Solace Energy",
    "Harbor Logistics", "Quantia Labs", "Copperleaf Foods", "Verdant Agritech", "Ironclad Materials",
    "Pioneer Rail", "Cobalt Aerospace", "Riverstone University", "Tidewater Institute", "Orchid Pharmaceuticals",
    "Granite Insurance", "Atlas Mining", "Araucaria Utilities", "Helix Genomics", "Juniper Textiles",
    "Mosaic Education", "Nova Semiconductors", "Redwood Research Council", "Terra Climate Fund",
    "Umbra Security Systems", "Vertex Shipping", "Willow Pet Care", "Zenith Satellites", "Estrela Foods",
    "Instituto Aurora", "Saltmarsh Ferries", "Brightpeak Solar", "Kestrel Analytics", "Marigold Bakeries",
    "Ondina Marine Lab", "Polaris Freight", "Quartzline Ceramics", "Rosewood Architects", "Tucano Airlines",
    "Ipe Forestry Cooperative", "Lagoa Data Center", "Cerrado Seeds",
]

SUBJECTS = {
    "business": ["warehouse automation technology", "last-mile delivery services", "a regional distribution network",
                 "plant-based snack products", "small-business lending", "an online grocery platform",
                 "commercial insurance products", "electric delivery vans", "recycled packaging materials"],
    "technology": ["edge computing chips", "a cloud data-storage service", "satellite broadband",
                   "speech recognition software", "industrial sensors", "agricultural drones",
                   "fiber-optic network upgrades", "battery management software", "a mobile banking app"],
    "research": ["drought-resistant wheat varieties", "coral reef restoration", "early detection of diabetes",
                 "low-cost water filtration", "soil carbon measurement", "urban air quality",
                 "solid-state battery materials", "sleep and memory in older adults", "antibiotic resistance in hospitals"],
    "general": ["a public library renovation", "a new city bike-sharing scheme", "a community health clinic",
                "a coastal wildlife reserve", "a youth coding program", "a regional food bank",
                "a new rail connection between two cities", "an annual science fair", "flood defence improvements"],
}

DATES = [
    "14 March", "3 January", "22 July", "9 November", "May 5", "August 18", "October 2, 2024",
    "February 27, 2025", "1 June 2023", "12 September 2024", "Monday", "Tuesday", "30 April",
    "December 11", "early April", "Q3 2024", "spring 2025", "25 December", "June 16", "7 October",
]

BT = ["business", "technology"]
RG = ["research", "general"]
RT = ["research", "technology"]
ALL = ["business", "technology", "research", "general"]

# (event label, n_orgs, allowed domains, templates). {d}=date, {a},{b}=organisations, {s}=subject.
EVENTS = [
    ("Partnership announcement", 2, ALL, [
        "On {d}, {a} announced a partnership with {b} to develop {s}.",
        "{a} and {b} said on {d} that they will work together on {s}.",
        "A new collaboration between {a} and {b}, focused on {s}, was unveiled {d_on}.",
    ]),
    ("Acquisition", 2, BT, [
        "{a} has agreed to acquire {b}, a company known for {s}, the firms confirmed on {d}.",
        "On {d}, {a} completed its purchase of {b}, expanding its work in {s}.",
    ]),
    ("Product launch", 1, BT, [
        "{a} launched {s} on {d}.",
        "On {d}, {a} introduced {s} to customers in three markets.",
        "Customers can now access {s} after {a} released it {d_on}.",
    ]),
    ("Funding round", 2, BT, [
        "{a} raised $12 million in a round led by {b} on {d} to expand {s}.",
        "On {d}, {b} led a new investment in {a}, which plans to scale {s}.",
    ]),
    ("Research publication", 1, RG, [
        "Researchers at {a} published a study on {s} on {d}.",
        "A paper released {d_on} by scientists from {a} examines {s}.",
    ]),
    ("Grant award", 2, RG, [
        "{b} awarded a grant to {a} on {d} for work on {s}.",
        "On {d}, {a} received funding from {b} to support {s}.",
    ]),
    ("Contract award", 2, BT, [
        "{a} won a contract from {b} on {d} to deliver {s}.",
        "On {d}, {b} selected {a} to supply {s}.",
    ]),
    ("Facility opening", 1, ALL, [
        "{a} opened a new facility dedicated to {s} on {d}.",
        "On {d}, {a} cut the ribbon on a site that will focus on {s}.",
    ]),
    ("Leadership appointment", 1, BT, [
        "{a} appointed a new chief executive on {d} to lead its push into {s}.",
        "On {d}, {a} named a new head of operations responsible for {s}.",
    ]),
    ("Conference presentation", 2, RT, [
        "Engineers from {a} presented results on {s} at a conference hosted by {b} on {d}.",
        "At an event organised by {b} on {d}, {a} shared early findings about {s}.",
    ]),
    ("Merger", 2, BT, [
        "{a} and {b} agreed on {d} to merge, combining their work in {s}.",
    ]),
    ("Expansion", 1, ALL, [
        "{a} announced on {d} that it is expanding its work on {s} into five new regions.",
        "Starting {d}, {a} will extend its work on {s} to rural communities.",
    ]),
    ("Project launch", 2, RG, [
        "{a} and {b} began a joint project on {s} on {d}.",
        "On {d}, {a} started a project on {s} with support from {b}.",
    ]),
]

NO_DATE_TEMPLATES = {
    "Partnership announcement": "{a} is partnering with {b} to develop {s}.",
    "Product launch": "{a} has released {s}.",
    "Research publication": "A new study from {a} looks at {s}.",
    "Funding round": "{a} secured new investment from {b} to grow {s}.",
}


def subject_display(s: str) -> str:
    return s[0].upper() + s[1:]


def render(rng: random.Random) -> tuple[str, dict]:
    event, n_orgs, domains, templates = rng.choice(EVENTS)
    domain = rng.choice(domains)
    s = rng.choice(SUBJECTS[domain])
    a, b = rng.sample(ORGS, 2)
    orgs = [a, b][:n_orgs]
    if event in NO_DATE_TEMPLATES and rng.random() < 0.25:
        text = NO_DATE_TEMPLATES[event].format(a=a, b=b, s=s)
        date = None
    else:
        d = rng.choice(DATES)
        t = rng.choice(templates)
        d_on = f"on {d}"
        if d.startswith(("Q3", "spring", "early")):
            d_on = f"in {d}"
            t = t.replace("on {d}", "in {d}").replace("On {d}", "In {d}").replace("Starting {d}", "From {d}")
        text = t.format(d=d, d_on=d_on, a=a, b=b, s=s)
        date = d
    # Organisation order follows first appearance in the text.
    orgs = sorted(orgs, key=text.index)
    target = {"date": date, "organizations": orgs, "event": event, "subject": subject_display(s)}
    return text, target, domain


def main() -> None:
    cfg = load_config()
    rng = random.Random(cfg["seed"])
    n_total = cfg["training_data"]["n_total"]
    sys_prompt = cfg["training_data"]["extraction_system_prompt"].strip()

    seen_text, seen_key, rows = set(), set(), []
    while len(rows) < n_total:
        text, target, domain = render(rng)
        key = (target["event"], target["subject"], tuple(sorted(target["organizations"])))
        if text in seen_text or key in seen_key:
            continue
        seen_text.add(text)
        seen_key.add(key)
        rows.append({
            "id": f"ext-{len(rows):03d}",
            "domain": domain,
            "messages": [
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": text},
                {"role": "assistant", "content": json.dumps(target, ensure_ascii=False)},
            ],
            "input": text,
            "target": target,
        })

    rng.shuffle(rows)
    n_val = cfg["training_data"]["n_validation"]
    val, train = rows[:n_val], rows[n_val:]
    write_jsonl(p(cfg["paths"]["train"]), train)
    write_jsonl(p(cfg["paths"]["validation"]), val)
    print(f"wrote {len(train)} train / {len(val)} validation examples")


if __name__ == "__main__":
    main()

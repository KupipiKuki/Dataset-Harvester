"""QAQC HANDOFF-1 iter1 — LIVE Hub E4 keep-on-missing probe (the ONE deliberate
network check; everything else in this task is offline).

Verifies against the REAL Hugging Face Hub (HF_TOKEN from env):
  1. the E1 defect, live: expand without 'tags' -> tags is None on every row;
     the module's _list_datasets_enriched (expand + tags) -> tags populated.
  2. camel-ai/physics (live: NO modality tag, task_categories:text-generation)
     is KEPT by the module's _candidate_passes_discovery_filter under
     modals:["text"] and under modals:["text"]+tasks:["text-generation"].
  3. a tags=None object (hub answers tags: None) is KEPT (no-tags survives).
  4. a metadata-less candidate (only region:us tag) is KEPT under modals:["text"].
  5. a modality:video candidate is DROPPED under modals:["text"].
  6. a no-modality candidate whose task CONTRADICTS (text-retrieval) is
     DROPPED under modals+text-generation, but KEPT under modals:["text"] alone.
  7. full live top-10 downloads list through the module's own filter.

Usage: python HANDOFF-1_iter1_qa_live_e4_probe.py
"""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import gemma_dataset_harvester as gh  # noqa: E402
from huggingface_hub import HfApi  # noqa: E402

token = os.environ.get("HF_TOKEN")
api = HfApi(token=token)
results = []


def step(name, payload):
    results.append({"step": name, **payload})
    print(f"== {name}: {json.dumps(payload, default=str)}")


OUT_JSON = Path(__file__).with_name("HANDOFF-1_iter1_qa_live_e4_probe.json")


# --- 1. E1 defect live: expand without tags -> tags None -------------------
no_tags_rows = list(api.list_datasets(search="physics", sort="downloads", limit=10,
                                      expand=["cardData", "gated", "lastModified", "sha"]))
step("expand WITHOUT tags (pre-fix wire)", {
    "all_tags_none": all(getattr(r, "tags", "x") is None for r in no_tags_rows),
    "sample": {r.id: repr(getattr(r, "tags", "<no attr>")) for r in no_tags_rows[:3]},
})
enriched_rows = list(gh._list_datasets_enriched(api, "physics", "downloads", 10))
step("module _list_datasets_enriched (expand + tags)", {
    "all_tags_populated": all(isinstance(getattr(r, "tags", None), list) and r.tags for r in enriched_rows),
    "camel_tags": next(r.tags for r in enriched_rows if r.id == "camel-ai/physics"),
})

# --- 2-6. real objects through the module's own descriptor + filter --------
RULE_MODALS = {"modals": ["text"]}
RULE_MODALS_TASKS = {"modals": ["text"], "tasks": ["text-generation"]}
cases = [
    ("camel-ai/physics", "no modality tag, task text-generation -> KEPT both rules"),
    ("panxy1019/Cylinder_ROM_PhysicsGeneralizable_Re20_200_100Re", "only region:us tag -> KEPT modals-only"),
    ("doanh25032004/video_gen_physics_real_video", "modality:video -> DROPPED modals:[text]"),
    ("mteb/cqadupstack-physics", "no modality, task text-retrieval -> DROPPED by modals+tasks, KEPT by modals alone"),
]
for pid, expect in cases:
    info = next((r for r in enriched_rows if r.id == pid), None)
    if info is None:
        info = api.dataset_info(pid, expand=["cardData", "gated", "lastModified", "sha", "tags"])
    desc = gh._discovery_metadata(info)
    step(f"candidate {pid} [{expect}]", {
        "tags": info.tags,
        "descriptor": desc,
        "kept modals=[text]": gh._candidate_passes_discovery_filter(pid, desc, RULE_MODALS),
        "kept modals=[text],tasks=[text-generation]": gh._candidate_passes_discovery_filter(pid, desc, RULE_MODALS_TASKS),
    })

# tags=None object (the hub's own cardData-only answer) through the filter
none_row = no_tags_rows[0]
desc_none = gh._discovery_metadata(none_row)
step(f"tags=None object {none_row.id}", {
    "descriptor": desc_none,
    "kept modals=[text]": gh._candidate_passes_discovery_filter(none_row.id, desc_none, RULE_MODALS),
    "kept modals+tasks": gh._candidate_passes_discovery_filter(none_row.id, desc_none, RULE_MODALS_TASKS),
})

# --- 7. live top-10 through the module's filter -----------------------------
ids = [d.id for d in enriched_rows]
descs = {d.id: gh._discovery_metadata(d) for d in enriched_rows}
kept = [i for i in ids if gh._candidate_passes_discovery_filter(i, descs[i], RULE_MODALS)]
step("live downloads top-10 under modals=[text]", {
    "candidates": ids,
    "kept": kept,
    "dropped": [i for i in ids if i not in kept],
    "camel_ai_physics_kept": "camel-ai/physics" in kept,
})

OUT_JSON.write_text(json.dumps(results, indent=2, default=str), encoding="utf-8")
print("PROBE_OK")

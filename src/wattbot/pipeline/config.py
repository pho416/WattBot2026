"""Single authoritative configuration source for the canonical CP profiles.

``configs/authoritative_pipeline.json`` records what was historically executed/promoted and what each profile may use.
``resolve_effective_config`` returns the fully resolved configuration plus a fingerprint; ``validate_live_matches_registry``
fails explicitly when the live code constants differ from the registry (undocumented override / drift). Nothing here dispatches
requests or alters pipeline behaviour.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
REGISTRY_PATH = REPO / "configs" / "authoritative_pipeline.json"


class ConfigDriftError(RuntimeError):
    pass


def load_registry(path: Path = REGISTRY_PATH) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def live_values() -> dict:
    """Values actually used by the code on the canonical path (read from the code, not from the registry)."""
    from wattbot.retrieval.b5_settings import EXPANSION_BYTES, FUSION_DEPTH
    from wattbot.pipeline.dispatch import CONTEXT, MODEL, PROVIDER
    from wattbot.generation.planner import PLANNER_PRESETS, build_planner_request
    from wattbot.generation.scope_prompt import SCOPE_V2_INSTRUCTIONS
    from wattbot.grounding.tolerance_vote import DEFAULT_NUMERIC_TOL
    out = {"model": MODEL, "m1_provider": PROVIDER, "context_reservation_tokens": CONTEXT,
           "b5_fusion_depth": FUSION_DEPTH, "b5_protected_expansion_bytes": EXPANSION_BYTES,
           "tolerance_e5": DEFAULT_NUMERIC_TOL,
           "scope_v2_instructions_sha256": hashlib.sha256(SCOPE_V2_INSTRUCTIONS.encode()).hexdigest(), "planner_presets": {}}
    for name, cfg in PLANNER_PRESETS.items():
        body = build_planner_request(MODEL, "x", cfg)
        out["planner_presets"][name] = {"reasoning_param": cfg.reasoning_param, "max_tokens": cfg.max_tokens,
                                        "temperature": body.get("temperature"), "request_has_reasoning_field": "reasoning" in body,
                                        "request_has_provider_field": "provider" in body}
    return out


def validate_live_matches_registry(registry: dict | None = None, live: dict | None = None) -> None:
    reg = registry or load_registry()
    live = live or live_values()
    exp = reg["expected_live"]
    diffs = []
    for k, v in exp.items():
        if k == "planner_presets":
            for name, want in v.items():
                got = live["planner_presets"].get(name)
                if got != want:
                    diffs.append(f"planner preset {name}: registry={want} live={got}")
        elif live.get(k) != v:
            diffs.append(f"{k}: registry={v!r} live={live.get(k)!r}")
    if diffs:
        raise ConfigDriftError("live configuration differs from configs/authoritative_pipeline.json: " + "; ".join(diffs))


def resolve_effective_config(profile: str, planner_preset: str = "P0", repair_mode: str | None = None, registry: dict | None = None, verifier_mode: str | None = None, packer_mode: str | None = None, source_local_mode: str | None = None, slot_mode: str | None = None) -> dict:
    """repair_mode / verifier_mode None -> the profile's registered default (frozen_cp: historical/off, candidate_v2: live_p1/registry)."""
    reg = registry or load_registry()
    if profile not in reg["profiles"]:
        raise ConfigDriftError(f"undocumented profile {profile!r}; registry profiles: {sorted(reg['profiles'])}")
    prof = reg["profiles"][profile]
    presets = reg["planner_presets"]
    if planner_preset not in presets:
        raise ConfigDriftError(f"undocumented planner preset {planner_preset!r}; registry presets: {sorted(presets)}")
    if planner_preset not in prof["allowed_planner_presets"]:
        raise ConfigDriftError(f"planner preset {planner_preset!r} is not allowed for profile {profile!r}")
    modes = reg["repair_modes"]
    repair_mode = repair_mode or prof["default_repair_mode"]
    if repair_mode not in modes:
        raise ConfigDriftError(f"undocumented planner repair mode {repair_mode!r}; registry modes: {sorted(modes)}")
    if repair_mode not in prof["allowed_repair_modes"]:
        raise ConfigDriftError(f"planner repair mode {repair_mode!r} is not allowed for profile {profile!r}")
    if repair_mode != "historical" and planner_preset != "P0":
        raise ConfigDriftError("a live repair mode requires the historical P0 initial planner (do not combine with --planner-preset P1)")
    verifier_mode = verifier_mode or prof.get("default_verifier_mode", "off")
    if verifier_mode not in reg.get("verifier_modes", {"off": 0}):
        raise ConfigDriftError(f"undocumented verifier mode {verifier_mode!r}")
    if verifier_mode not in prof.get("allowed_verifier_modes", ["off"]):
        raise ConfigDriftError(f"verifier mode {verifier_mode!r} is not allowed for profile {profile!r}")
    packer_mode = packer_mode or prof.get("default_packer_mode", "off")
    if packer_mode not in reg.get("packer_modes", {"off": 0}):
        raise ConfigDriftError(f"undocumented packer mode {packer_mode!r}")
    if packer_mode not in prof.get("allowed_packer_modes", ["off"]):
        raise ConfigDriftError(f"packer mode {packer_mode!r} is not allowed for profile {profile!r}")
    source_local_mode = source_local_mode or prof.get("default_source_local_mode", "off")
    if source_local_mode not in reg.get("source_local_modes", {"off": 0}):
        raise ConfigDriftError(f"undocumented source-local mode {source_local_mode!r}")
    if source_local_mode not in prof.get("allowed_source_local_modes", ["off"]):
        raise ConfigDriftError(f"source-local mode {source_local_mode!r} is not allowed for profile {profile!r}")
    slot_mode = slot_mode or prof.get("default_slot_mode", "off")
    if slot_mode not in reg.get("slot_modes", {"off": 0}):
        raise ConfigDriftError(f"undocumented slot-verifier mode {slot_mode!r}")
    if slot_mode not in prof.get("allowed_slot_modes", ["off"]):
        raise ConfigDriftError(f"slot-verifier mode {slot_mode!r} is not allowed for profile {profile!r}")
    comps = {cid: reg["components"][cid] for cid in prof["components"] if cid != "planner_repair_live_p1"}
    eff = {"profile": profile, "planner_preset": planner_preset, "planner_preset_status": presets[planner_preset]["status"],
           "planner_preset_config": presets[planner_preset]["config"],
           "components": {cid: {"status": c["status"], "config": c["config"]} for cid, c in comps.items()}}
    if repair_mode != "historical":
        # repair-mode keys only for non-historical modes, so the historical (frozen_cp) fingerprint is unchanged
        eff["planner_repair_mode"] = repair_mode
        eff["planner_repair_mode_status"] = modes[repair_mode]["status"]
        eff["components"]["planner_repair_live_p1"] = {"status": reg["components"]["planner_repair_live_p1"]["status"], "config": reg["components"]["planner_repair_live_p1"]["config"]}
        eff["challenger_notice"] = f"planner repair mode {repair_mode} is {modes[repair_mode]['status']}, not the historical baseline"
    if verifier_mode != "off":
        # verifier keys only when enabled, so verifier-off fingerprints equal the pre-verifier ones
        eff["verifier_mode"] = verifier_mode
        eff["components"]["deterministic_verifier"] = {"status": reg["components"]["deterministic_verifier"]["status"], "config": reg["components"]["deterministic_verifier"]["config"]}
    if packer_mode != "off":
        # packer keys only when enabled, so packer-off fingerprints equal the pre-packer-rule ones
        eff["packer_mode"] = packer_mode
        eff["components"]["packer_query_top1"] = {"status": reg["components"]["packer_query_top1"]["status"], "config": reg["components"]["packer_query_top1"]["config"]}
    if slot_mode != "off":
        eff["slot_mode"] = slot_mode
        eff["components"]["slot_boundary_verifier"] = {"status": reg["components"]["slot_boundary_verifier"]["status"], "config": reg["components"]["slot_boundary_verifier"]["config"]}
    if source_local_mode != "off":
        # keys only when enabled, so source-local-off fingerprints equal the earlier ones
        eff["source_local_mode"] = source_local_mode
        eff["components"]["source_local_recovery"] = {"status": reg["components"]["source_local_recovery"]["status"], "config": reg["components"]["source_local_recovery"]["config"]}
    if presets[planner_preset]["status"] != "FROZEN_BASELINE":
        eff["challenger_notice"] = f"planner preset {planner_preset} is {presets[planner_preset]['status']}, not the historical baseline"
    blob = json.dumps(eff, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
    eff["fingerprint"] = hashlib.sha256(blob).hexdigest()
    return eff


def effective_config_diff(a: dict, b: dict) -> dict:
    """Component-level differences between two resolved effective configurations."""
    out = {}
    for cid in sorted(set(a["components"]) | set(b["components"])):
        ca, cb = a["components"].get(cid), b["components"].get(cid)
        if ca != cb:
            out[cid] = {a["profile"]: ca, b["profile"]: cb}
    if a["planner_preset"] != b["planner_preset"]:
        out["planner_preset"] = {a["profile"]: a["planner_preset"], b["profile"]: b["planner_preset"]}
    return out

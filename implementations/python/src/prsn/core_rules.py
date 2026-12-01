# Copyright 2026 Jared Zimmerman
# SPDX-License-Identifier: Apache-2.0
"""Spec 1.2 rules shared with ``.styl`` and ``.scen`` (core/spec/core.md §3 to §6):
authored material of fictional people, index records (captions, reference sets,
descriptors, held-out splits), and vendor and adapter references.

These are the ``authored``, ``index`` and ``consent`` rules of the conformance
table in spec/prsn.md, the 1.2 additions to ``type-fields``, and the 1.2 part of
``spec-fields`` (a file using any 1.2 record or the ``authored`` tier declares
``spec`` >= 1.2). Per-entry rules follow core/schemas/rules.schema.json; the
cross-entry rules follow core/tools/dtwin_checks.py. Standard library only.
"""

from __future__ import annotations

import re

from .canonical import JSONError, parse
from .package import Issue

INDEX_KINDS = ("captions", "refset", "descriptor", "holdout")

_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_CONTENT_ID_RE = re.compile(r"^sha256:[0-9a-f]{64}$")
_DATETIME_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?(Z|[+-]\d{2}:\d{2})$")
_SAMPLES_TRAINING_RE = re.compile(r"^[a-z0-9._-]+/(samples|training)/")
_SAMPLES_RE = re.compile(r"^[a-z0-9._-]+/samples/")
_TRAINING_RE = re.compile(r"^[a-z0-9._-]+/training/")
_ATTRIBUTES_RE = re.compile(r"^[a-z0-9._-]+/attributes/")
_INDEX_PATH_RE = re.compile(r"^[a-z0-9._-]+/[a-z0-9._-]+\.json$")
_INDEX_TYPE_RE = re.compile(r"\.(captions|refset|descriptor|holdout)$")
_CAPTION_CONVENTION_RE = re.compile(r"^(natural|tags|[a-z0-9][a-z0-9-]*(\.[a-z0-9][a-z0-9-]*){2,})$")
_PALETTE_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


def _origin(e: dict) -> dict:
    o = e.get("origin")
    return o if isinstance(o, dict) else {}


def _role(e: dict) -> str:
    parts = str(e.get("path", "")).split("/")
    return parts[1] if len(parts) > 2 else ""


def _kind(e: dict) -> str:
    return str(e.get("type", "")).rsplit(".", 1)[-1]


def _is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _is_num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _nonempty_str(v) -> bool:
    return isinstance(v, str) and len(v) >= 1


def _spec_ge(m: dict, want: tuple[int, int]) -> bool:
    spec = m.get("spec")
    if not isinstance(spec, str) or "." not in spec:
        return False
    try:
        return tuple(int(x) for x in spec.split(".", 1)) >= want
    except ValueError:
        return False


# --------------------------------------------------------------------------- #
# per-entry rules (core/schemas/rules.schema.json)
# --------------------------------------------------------------------------- #


def _authored_entry(e: dict, err) -> None:
    p = e.get("path", "?")
    o = _origin(e)
    # authoredSynthetic (core.md §4.2)
    if (
        _SAMPLES_TRAINING_RE.search(str(p))
        and "origin" in e
        and o.get("synthetic") is True
        and o.get("tier") == "authored"
    ):
        approved = o.get("approved")
        if not (
            isinstance(approved, dict)
            and isinstance(approved.get("by"), str)
            and isinstance(approved.get("at"), str)
            and _DATETIME_RE.match(approved["at"])
        ):
            err("authored", f"{p}: authored synthetic material needs `origin.approved` {{by, at}}")
        lineage = o.get("lineage")
        if "lineage" not in o or not _is_int(lineage) or lineage < 0:
            err("authored", f"{p}: authored synthetic material needs an integer `origin.lineage` >= 0")
        if "lineage" in o and not (_is_num(lineage) and lineage < 1) and "derivation" not in e:
            err("authored", f"{p}: lineage {lineage} needs a `derivation`")
        if o.get("anchor") is not True and "admit" not in o:
            err("authored", f"{p}: a non-anchor authored synthetic sample needs `origin.admit`")
    # anchorRule (core.md §4.3)
    if o.get("anchor") is True:
        if not _SAMPLES_RE.search(str(p)):
            err("authored", f"{p}: an anchor is a samples/ entry")
        if "lineage" not in o or not _is_num(o["lineage"]) or o["lineage"] != 0:
            err("authored", f"{p}: an anchor has `origin.lineage: 0`")
    # renderRule (core.md §4.4)
    if o.get("render") is True:
        if "derivation" not in e:
            err("authored", f"{p}: a render needs a `derivation`")
        if not _TRAINING_RE.search(str(p)):
            err("authored", f"{p}: a render belongs in training/")


def _type_fields_entry(e: dict, err) -> None:
    p = e.get("path", "?")
    t = str(e.get("type", ""))
    # attributesRule (core.md §3)
    if _ATTRIBUTES_RE.search(str(p)):
        if "origin" not in e:
            err("type-fields", f"{p}: attributes/ entries carry `origin`")
        if "media" in e and e["media"] not in ("application/json", "text/markdown"):
            err("type-fields", f"{p}: attributes/ entries are JSON or Markdown")
    # vendorRef (core.md §6.3)
    if t.endswith(".image.vendor-ref"):
        for f in ("vendor", "kind", "value", "portable", "created_from"):
            if f not in e:
                err("type-fields", f"{p}: vendor reference needs `{f}`")
        if "portable" in e and e["portable"] is not False:
            err("type-fields", f"{p}: a vendor reference is never `portable`")
        for f in ("vendor", "kind", "value"):
            if f in e and not _nonempty_str(e[f]):
                err("type-fields", f"{p}: `{f}` must be a non-empty string")
        cf = e.get("created_from")
        if "created_from" in e and not (
            isinstance(cf, list) and cf and all(isinstance(h, str) and _SHA256_RE.match(h) for h in cf)
        ):
            err("type-fields", f"{p}: `created_from` must be a non-empty list of SHA-256 hashes")
    # adapterRef (core.md §6.2)
    if t.endswith(".image.adapter-ref"):
        for f in ("adapter", "refset"):
            if f not in e:
                err("type-fields", f"{p}: adapter reference needs `{f}`")
        a = e.get("adapter")
        if "adapter" in e and not (
            isinstance(a, dict)
            and "key" in a
            and "license" in a
            and isinstance(a["key"], str)
            and _nonempty_str(a["license"])
        ):
            err("type-fields", f"{p}: `adapter` needs `key` and `license`")
        if "refset" in e and not (isinstance(e["refset"], str) and _SHA256_RE.match(e["refset"])):
            err("type-fields", f"{p}: `refset` must be a SHA-256")


def _index_entry(e: dict, err) -> None:
    """indexRecord (core.md §5)."""
    t = e.get("type")
    if not isinstance(t, str) or not _INDEX_TYPE_RE.search(t):
        return
    p = e.get("path", "?")
    if not (isinstance(p, str) and _INDEX_PATH_RE.match(p)):
        err("index", f"{p}: index records are <modality>/<name>.json")
    if "critical" in e and e["critical"] is not False:
        err("index", f"{p}: index records are never critical")
    authored_descriptor = t.endswith(".descriptor") and "origin" in e and _origin(e).get("tier") == "authored"
    if "derivation" not in e and not authored_descriptor:
        err("index", f"{p}: index records carry a `derivation` (or, a descriptor, an authored `origin`)")


# --------------------------------------------------------------------------- #
# index payloads (core/schemas/{captions,refset,descriptor,holdout}.schema.json)
# --------------------------------------------------------------------------- #


def _payload_errors(kind: str, d) -> list[str]:
    if not isinstance(d, dict):
        return ["payload must be an object"]
    out: list[str] = []

    def need(*keys):
        for k in keys:
            if k not in d:
                out.append(f"needs `{k}`")

    def opt_str(k):
        if k in d and not _nonempty_str(d[k]):
            out.append(f"`{k}` must be a non-empty string")

    items = d.get("items")
    if kind == "captions":
        need("convention", "excludes", "items")
        if "convention" in d and not (isinstance(d["convention"], str) and _CAPTION_CONVENTION_RE.match(d["convention"])):
            out.append("`convention` is not natural, tags or a reverse-DNS name")
        opt_str("state")
        opt_str("trigger")
        ex = d.get("excludes")
        if "excludes" in d and not (
            isinstance(ex, list)
            and ex
            and len(set(map(str, ex))) == len(ex)
            and all(x in ("identity", "style", "place", "prop") for x in ex)
        ):
            out.append("`excludes` must be a non-empty set of identity/style/place/prop")
        if "items" in d:
            if not (isinstance(items, list) and items):
                out.append("`items` must be a non-empty list")
            else:
                for it in items:
                    if not (
                        isinstance(it, dict)
                        and isinstance(it.get("sha256"), str)
                        and _SHA256_RE.match(it["sha256"])
                        and _nonempty_str(it.get("text"))
                    ):
                        out.append("each item needs a SHA-256 `sha256` and non-empty `text`")
    elif kind == "refset":
        need("target", "items")
        tgt = d.get("target")
        if "target" in d:
            slots = tgt.get("slots") if isinstance(tgt, dict) else None
            if not (
                isinstance(tgt, dict)
                and _nonempty_str(tgt.get("key"))
                and isinstance(slots, dict)
                and slots
                and all(_is_int(v) and v >= 1 for v in slots.values())
                and ("version" not in tgt or isinstance(tgt["version"], str))
            ):
                out.append("`target` needs `key` and `slots` (name -> count >= 1)")
        opt_str("state")
        if "items" in d:
            if not (isinstance(items, list) and items):
                out.append("`items` must be a non-empty list")
            else:
                for it in items:
                    if not (
                        isinstance(it, dict)
                        and isinstance(it.get("sha256"), str)
                        and _SHA256_RE.match(it["sha256"])
                        and _nonempty_str(it.get("slot"))
                        and _is_int(it.get("rank"))
                        and it["rank"] >= 1
                        and ("weight" not in it or _is_num(it["weight"]))
                    ):
                        out.append("each item needs a SHA-256 `sha256`, a `slot` and a `rank` >= 1")
        comp = d.get("composite")
        if "composite" in d and not (
            isinstance(comp, dict)
            and isinstance(comp.get("cache"), str)
            and _CONTENT_ID_RE.match(comp["cache"])
            and ("layout" not in comp or isinstance(comp["layout"], str))
        ):
            out.append("`composite.cache` must be a content id")
    elif kind == "descriptor":
        need("text")
        opt_str("state")
        opt_str("text")
        for k in ("invariants", "avoid"):
            if k in d and not (isinstance(d[k], list) and all(_nonempty_str(x) for x in d[k])):
                out.append(f"`{k}` must be a list of non-empty strings")
        if "fields" in d and not isinstance(d["fields"], dict):
            out.append("`fields` must be an object")
        if "palette" in d and not (
            isinstance(d["palette"], list) and all(isinstance(x, str) and _PALETTE_RE.match(x) for x in d["palette"])
        ):
            out.append("`palette` must be a list of #rrggbb colours")
    elif kind == "holdout":
        need("seed", "items")
        if "seed" in d and not _is_int(d["seed"]):
            out.append("`seed` must be an integer")
        if "items" in d and not (
            isinstance(items, list)
            and len(set(map(str, items))) == len(items)
            and all(isinstance(h, str) and _SHA256_RE.match(h) for h in items)
        ):
            out.append("`items` must be a list of distinct SHA-256 hashes")
        if "method" in d and not isinstance(d["method"], str):
            out.append("`method` must be a string")
        if "strata" in d and not isinstance(d["strata"], str):
            out.append("`strata` must be a string")
        if "fraction" in d and not (_is_num(d["fraction"]) and 0 < d["fraction"] < 1):
            out.append("`fraction` must be in (0, 1)")
    return out


# --------------------------------------------------------------------------- #
# cross-entry rules (core/tools/dtwin_checks.py)
# --------------------------------------------------------------------------- #


def _check_authored(entries: list[dict], allowed: bool, err) -> None:
    """§4.1 authored only for a fictional person; §4.3 a file with authored
    material keeps an anchor, and lineage is 1 + the highest lineage among the
    authored inputs of its derivation; §4.4 renders only in .scen."""

    def tier(e):
        return _origin(e).get("was") or _origin(e).get("tier")

    authored = [e for e in entries if tier(e) == "authored"]
    if authored and not allowed:
        for e in authored:
            err("authored", f"{e.get('path')}: tier `authored` is not valid for a real person")
        return
    if authored and not any(_origin(e).get("anchor") is True for e in authored):
        err("authored", "the file holds authored material but no anchor (origin.anchor: true)")
    by_sha = {e.get("sha256"): e for e in entries}
    for e in authored:
        lin = _origin(e).get("lineage")
        if not _is_int(lin) or lin == 0:
            continue
        inputs = (e.get("derivation") or {}).get("inputs") if isinstance(e.get("derivation"), dict) else None
        ins = [by_sha.get(i.get("sha256")) for i in inputs or [] if isinstance(i, dict)]
        parents = [_origin(x).get("lineage") for x in ins if x and _is_int(_origin(x).get("lineage"))]
        if not parents:
            err("authored", f"{e.get('path')}: lineage {lin} but its derivation names no authored sample of this file")
        elif lin != 1 + max(parents):
            err("authored", f"{e.get('path')}: lineage {lin}, expected {1 + max(parents)} from its inputs")
    for e in entries:
        if _origin(e).get("render") is True:
            err("authored", f"{e.get('path')}: `origin.render` is only valid in a .scen")


def _check_index(entries: list[dict], files: dict[str, bytes], err) -> None:
    """§5: payloads match their schemas; every hash resolves; reference-set slots
    exist; anchors are never held out; held-out samples feed no caption,
    reference set, training set or generator."""
    by_sha = {e.get("sha256"): e for e in entries}
    payloads: dict[str, dict] = {}
    for e in entries:
        kind = _kind(e)
        if kind not in INDEX_KINDS or e.get("path") not in files:
            continue
        p = e["path"]
        try:
            payload = parse(files[p])
        except JSONError as ex:
            err("index", f"{p}: not strict JSON: {ex}")
            continue
        for x in _payload_errors(kind, payload):
            err("index", f"{p}: {x}")
        if not isinstance(payload, dict):
            continue
        payloads[p] = payload
        roles = ("samples",) if kind in ("refset", "holdout") else ("samples", "training")
        target = payload.get("target") if isinstance(payload.get("target"), dict) else {}
        slots = target.get("slots") if isinstance(target.get("slots"), dict) else {}
        items = payload.get("items") if isinstance(payload.get("items"), list) else []
        for it in items:
            h = it if isinstance(it, str) else (it.get("sha256") if isinstance(it, dict) else None)
            tgt = by_sha.get(h) if isinstance(h, str) else None
            if tgt is None:
                err("index", f"{p}: item {str(h)[:12]}… does not resolve to an entry of this file")
            elif _role(tgt) not in roles:
                err("index", f"{p}: item {tgt.get('path')} is not under {'/'.join(roles)}")
            elif kind == "holdout" and _origin(tgt).get("anchor") is True:
                err("index", f"{p}: anchor {tgt.get('path')} is held out; anchors never are")
            if kind == "refset" and isinstance(it, dict) and it.get("slot") not in slots:
                err("index", f"{p}: slot {it.get('slot')!r} is not one of target.slots")

    held: set = set()
    for e in entries:
        if _kind(e) == "holdout":
            items = (payloads.get(e.get("path")) or {}).get("items")
            held |= {h for h in items or [] if isinstance(h, str)}
    if not held:
        return
    for e in entries:
        p = e.get("path")
        pay = payloads.get(p) or {}
        if _kind(e) in ("captions", "refset"):
            for it in pay.get("items") or []:
                if isinstance(it, dict) and it.get("sha256") in held:
                    err("index", f"{p}: names held-out sample {it['sha256'][:12]}…")
        ts = e.get("training_samples")
        used = {h for h in ts if isinstance(h, str)} if isinstance(ts, list) else set()
        if _role(e) == "generation" and isinstance(e.get("derivation"), dict):
            used |= {
                i.get("sha256") for i in e["derivation"].get("inputs") or [] if isinstance(i, dict)
            }
        if used & held:
            err("index", f"{p}: trains on or generates from held-out sample(s)")


def _check_references(entries: list[dict], subject: dict, err) -> None:
    """§6: vendor references name samples of this file and a consented vendor;
    adapter references name a reference set; adapters name their captions and
    training samples."""
    by_sha = {e.get("sha256"): e for e in entries}
    consent = subject.get("consent") if isinstance(subject.get("consent"), dict) else {}
    vendors = {v for v in consent.get("vendors") or [] if isinstance(v, str)}
    for e in entries:
        p, t = e.get("path"), str(e.get("type", ""))
        if t.endswith(".image.vendor-ref"):
            cf = e.get("created_from")
            for h in cf if isinstance(cf, list) else []:
                if _role(by_sha.get(h) or {}) != "samples":
                    err("type-fields", f"{p}: created_from {str(h)[:12]}… is not a sample of this file")
            if e.get("vendor") not in vendors:
                err("consent", f"{p}: vendor {e.get('vendor')!r} is not in person.json consent.vendors")
        if t.endswith(".image.adapter-ref") and _kind(by_sha.get(e.get("refset")) or {}) != "refset":
            err("type-fields", f"{p}: refset does not name a reference-set record of this file")
        if "training_captions" in e and _kind(by_sha.get(e["training_captions"]) or {}) != "captions":
            err("type-fields", f"{p}: training_captions does not name a captions record of this file")
        ts = e.get("training_samples")
        for h in ts if isinstance(ts, list) else []:
            if _role(by_sha.get(h) or {}) not in ("samples", "training"):
                err("type-fields", f"{p}: training sample {str(h)[:12]}… is not a sample or training entry")


def check_v12(m: dict, entries: list[dict], files: dict[str, bytes], subject: dict, issues: list[Issue]) -> None:
    """Run the spec 1.2 rules, appending errors to ``issues``."""

    def err(rule: str, msg: str) -> None:
        issues.append(Issue("error", rule, msg))

    for e in entries:
        _authored_entry(e, err)
        _index_entry(e, err)
        _type_fields_entry(e, err)

    subject = subject if isinstance(subject, dict) else {}
    _check_authored(entries, subject.get("kind", "real") == "fictional", err)
    _check_index(entries, files, err)
    _check_references(entries, subject, err)

    if not _spec_ge(m, (1, 2)):
        for e in entries:
            t = str(e.get("type", ""))
            if (
                _origin(e).get("tier") == "authored"
                or _kind(e) in INDEX_KINDS
                or t in ("org.prsn.body.sample", "org.prsn.image.vendor-ref", "org.prsn.image.adapter-ref")
            ):
                err("spec-fields", f"{e.get('path')}: a 1.2 record or the `authored` tier needs spec >= 1.2")

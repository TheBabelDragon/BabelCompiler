# -*- coding: utf-8 -*-
"""
Opt-in deterministic VM profiling (Sprint 4).

Records dynamic execution counts and workload characteristics without
altering program semantics.  Canonical JSON reports are stable across
runs and environments (no timestamps or host-dependent fields in the
comparison payload).

See ``spec/profiling.md``.
"""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from .bytecode import Op

PROFILE_SCHEMA_VERSION = "1.0.0"

# Exact built-in types whose ``len()`` is guaranteed not to run user code.
# Subclasses are intentionally excluded: they may override ``__len__``.
_SAFE_LEN_TYPES = (str, bytes, bytearray, list, tuple, dict, set, frozenset)


def safe_len(value: Any) -> Optional[int]:
    """Return ``len(value)`` only for exact safe built-in containers.

    Profiling must never invoke arbitrary user ``__len__`` (or other dunder
    methods) solely to collect statistics.  Returns ``None`` when the
    measurement cannot be guaranteed safe; callers should omit the
    observation rather than guess.
    """
    if type(value) in _SAFE_LEN_TYPES:
        return len(value)
    return None


def _type_name(value: Any) -> str:
    """Stable type label for operand/result distributions.

    Uses only ``type()`` / ``isinstance`` checks — never calls user methods.
    """
    if value is None:
        return "unit"
    if isinstance(value, bool):
        return "bool"
    if isinstance(value, int):
        return "int"
    if isinstance(value, str):
        return "str"
    if isinstance(value, list):
        return "list"
    if isinstance(value, tuple):
        return "tuple"
    if isinstance(value, dict):
        return "map"
    if type(value).__name__ == "Closure":
        return "closure"
    if callable(value):
        return "callable"
    return type(value).__name__


@dataclass
class ProfileCollector:
    """
    Accumulates dynamic execution statistics for one or more VM calls.

    All counters are pure integers / sorted maps so serialisation is
    deterministic.  Wall-clock timing is intentionally *not* stored in
    the canonical report (it is non-deterministic across machines).
    """

    enabled: bool = True
    opcode_counts: Counter = field(default_factory=Counter)
    opcode_by_function: Dict[str, Counter] = field(default_factory=dict)
    type_dist: Dict[str, Counter] = field(default_factory=dict)
    seq_lengths: Counter = field(default_factory=Counter)
    collection_sizes: Counter = field(default_factory=Counter)
    map_lookup_count: int = 0
    map_sizes_observed: Counter = field(default_factory=Counter)
    sha256_count: int = 0
    sha256_input_sizes: Counter = field(default_factory=Counter)
    map_seq_iterations: int = 0
    fold_iterations: int = 0
    call_count: int = 0
    make_closure_count: int = 0
    branch_taken: int = 0
    branch_not_taken: int = 0
    entry_calls: Counter = field(default_factory=Counter)

    def reset(self) -> None:
        """Clear all counters while keeping enabled flag."""
        self.opcode_counts.clear()
        self.opcode_by_function.clear()
        self.type_dist.clear()
        self.seq_lengths.clear()
        self.collection_sizes.clear()
        self.map_lookup_count = 0
        self.map_sizes_observed.clear()
        self.sha256_count = 0
        self.sha256_input_sizes.clear()
        self.map_seq_iterations = 0
        self.fold_iterations = 0
        self.call_count = 0
        self.make_closure_count = 0
        self.branch_taken = 0
        self.branch_not_taken = 0
        self.entry_calls.clear()

    def record_op(self, op: Op, function_name: str) -> None:
        name = op.name
        self.opcode_counts[name] += 1
        if function_name not in self.opcode_by_function:
            self.opcode_by_function[function_name] = Counter()
        self.opcode_by_function[function_name][name] += 1

    def record_type(self, key: str, value: Any) -> None:
        t = _type_name(value)
        if key not in self.type_dist:
            self.type_dist[key] = Counter()
        self.type_dist[key][t] += 1

    def record_seq_length(self, n: int) -> None:
        self.seq_lengths[n] += 1

    def record_collection_size(self, n: int) -> None:
        self.collection_sizes[n] += 1

    def record_map_lookup(self, mapping: Any) -> None:
        """Record one map lookup; size is observed only for safe built-ins."""
        self.map_lookup_count += 1
        size = safe_len(mapping)
        if size is not None:
            self.map_sizes_observed[size] += 1

    def record_sha256(self, s: Any) -> None:
        """Record one SHA256 invocation.

        Input size is measured in **UTF-8 bytes** for exact ``str`` (same
        encoding the VM hashes).  Exact ``bytes`` / ``bytearray`` use
        ``len``.  Other types omit the size observation — never call user
        ``__len__`` solely for profiling.
        """
        self.sha256_count += 1
        if type(s) is str:
            self.sha256_input_sizes[len(s.encode("utf-8"))] += 1
        elif type(s) in (bytes, bytearray):
            self.sha256_input_sizes[len(s)] += 1

    def record_seq_length_of(self, value: Any) -> None:
        """Observe sequence length only when ``safe_len`` succeeds."""
        n = safe_len(value)
        if n is not None:
            self.seq_lengths[n] += 1

    def record_collection_size_of(self, value: Any) -> None:
        """Observe collection size only when ``safe_len`` succeeds."""
        n = safe_len(value)
        if n is not None:
            self.collection_sizes[n] += 1

    def record_map_seq_iteration(self) -> None:
        """Count one attempted MAP_SEQ callback invocation.

        Call once per element *before* invoking the mapped function so a
        raising callback is still counted.  Sequence-length observation is
        recorded separately via ``record_seq_length``.
        """
        self.map_seq_iterations += 1

    def record_fold_iteration(self) -> None:
        """Count one attempted FOLD callback invocation.

        Call once per element *before* invoking the fold function so a
        raising callback is still counted.  Sequence-length observation is
        recorded separately via ``record_seq_length``.
        """
        self.fold_iterations += 1

    def record_call(self) -> None:
        self.call_count += 1

    def record_make_closure(self) -> None:
        self.make_closure_count += 1

    def record_branch(self, taken: bool) -> None:
        if taken:
            self.branch_taken += 1
        else:
            self.branch_not_taken += 1

    def record_entry(self, name: str) -> None:
        self.entry_calls[name] += 1

    def to_report(
        self,
        *,
        workload: str = "",
        workload_inputs: Optional[List[str]] = None,
        vm_config: Optional[Dict[str, Any]] = None,
        notes: str = "",
    ) -> Dict[str, Any]:
        def _sorted_counter(c: Counter) -> Dict[str, int]:
            return {str(k): int(v) for k, v in sorted(c.items(), key=lambda x: str(x[0]))}

        by_fn: Dict[str, Dict[str, int]] = {}
        for fname in sorted(self.opcode_by_function.keys()):
            by_fn[fname] = _sorted_counter(self.opcode_by_function[fname])

        type_dist: Dict[str, Dict[str, int]] = {}
        for key in sorted(self.type_dist.keys()):
            type_dist[key] = _sorted_counter(self.type_dist[key])

        report: Dict[str, Any] = {
            "schema_version": PROFILE_SCHEMA_VERSION,
            "workload": workload,
            "workload_inputs": list(workload_inputs or []),
            "vm_config": dict(vm_config or {"profiling": True}),
            "notes": notes,
            "dynamic": {
                "opcode_counts": _sorted_counter(self.opcode_counts),
                "opcode_by_function": by_fn,
                "type_distributions": type_dist,
                "seq_lengths": _sorted_counter(self.seq_lengths),
                "collection_sizes": _sorted_counter(self.collection_sizes),
                "map_lookup_count": self.map_lookup_count,
                "map_sizes_observed": _sorted_counter(self.map_sizes_observed),
                "sha256_count": self.sha256_count,
                "sha256_input_sizes": _sorted_counter(self.sha256_input_sizes),
                "map_seq_iterations": self.map_seq_iterations,
                "fold_iterations": self.fold_iterations,
                "call_count": self.call_count,
                "make_closure_count": self.make_closure_count,
                "branch_taken": self.branch_taken,
                "branch_not_taken": self.branch_not_taken,
                "entry_calls": _sorted_counter(self.entry_calls),
                "total_opcodes": int(sum(self.opcode_counts.values())),
            },
        }
        return report

    def to_json(
        self,
        *,
        workload: str = "",
        workload_inputs: Optional[List[str]] = None,
        vm_config: Optional[Dict[str, Any]] = None,
        notes: str = "",
        indent: int = 2,
    ) -> str:
        report = self.to_report(
            workload=workload,
            workload_inputs=workload_inputs,
            vm_config=vm_config,
            notes=notes,
        )
        return json.dumps(
            report,
            sort_keys=True,
            indent=indent,
            separators=(",", ": "),
            ensure_ascii=False,
        ) + "\n"


def merge_reports(reports: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Aggregate compatible profiling reports.

    Rejects reports with a schema_version other than
    ``PROFILE_SCHEMA_VERSION`` or with a ``vm_config`` that differs from
    the first report (aside from benign per-report keys such as
    ``input_size``).  Silent mixing of incompatible runs is not allowed.
    """
    if not reports:
        raise ValueError("no reports to merge")

    def _core_vm_config(cfg: Any) -> Dict[str, Any]:
        if not isinstance(cfg, dict):
            return {}
        return {k: v for k, v in cfg.items() if k != "input_size"}

    first_schema = reports[0].get("schema_version")
    if first_schema != PROFILE_SCHEMA_VERSION:
        raise ValueError(
            f"incompatible schema_version {first_schema!r}; "
            f"expected {PROFILE_SCHEMA_VERSION!r}"
        )
    first_vm = _core_vm_config(reports[0].get("vm_config"))
    for i, r in enumerate(reports):
        sv = r.get("schema_version")
        if sv != PROFILE_SCHEMA_VERSION:
            raise ValueError(
                f"report[{i}] schema_version {sv!r} incompatible with "
                f"{PROFILE_SCHEMA_VERSION!r}"
            )
        vm = _core_vm_config(r.get("vm_config"))
        if vm != first_vm:
            raise ValueError(
                f"report[{i}] vm_config {vm!r} incompatible with {first_vm!r}"
            )

    base = {
        "schema_version": PROFILE_SCHEMA_VERSION,
        "workload": reports[0].get("workload", ""),
        "workload_inputs": [],
        "vm_config": reports[0].get("vm_config", {}),
        "notes": "merged",
        "dynamic": {
            "opcode_counts": Counter(),
            "opcode_by_function": {},
            "type_distributions": {},
            "seq_lengths": Counter(),
            "collection_sizes": Counter(),
            "map_lookup_count": 0,
            "map_sizes_observed": Counter(),
            "sha256_count": 0,
            "sha256_input_sizes": Counter(),
            "map_seq_iterations": 0,
            "fold_iterations": 0,
            "call_count": 0,
            "make_closure_count": 0,
            "branch_taken": 0,
            "branch_not_taken": 0,
            "entry_calls": Counter(),
            "total_opcodes": 0,
        },
    }
    inputs: List[str] = []
    for r in reports:
        inputs.extend(r.get("workload_inputs") or [])
        d = r.get("dynamic") or {}
        base["dynamic"]["opcode_counts"].update(d.get("opcode_counts") or {})
        for fn, counts in (d.get("opcode_by_function") or {}).items():
            if fn not in base["dynamic"]["opcode_by_function"]:
                base["dynamic"]["opcode_by_function"][fn] = Counter()
            base["dynamic"]["opcode_by_function"][fn].update(counts)
        for key, counts in (d.get("type_distributions") or {}).items():
            if key not in base["dynamic"]["type_distributions"]:
                base["dynamic"]["type_distributions"][key] = Counter()
            base["dynamic"]["type_distributions"][key].update(counts)
        base["dynamic"]["seq_lengths"].update(d.get("seq_lengths") or {})
        base["dynamic"]["collection_sizes"].update(d.get("collection_sizes") or {})
        base["dynamic"]["map_lookup_count"] += int(d.get("map_lookup_count") or 0)
        base["dynamic"]["map_sizes_observed"].update(d.get("map_sizes_observed") or {})
        base["dynamic"]["sha256_count"] += int(d.get("sha256_count") or 0)
        base["dynamic"]["sha256_input_sizes"].update(d.get("sha256_input_sizes") or {})
        base["dynamic"]["map_seq_iterations"] += int(d.get("map_seq_iterations") or 0)
        base["dynamic"]["fold_iterations"] += int(d.get("fold_iterations") or 0)
        base["dynamic"]["call_count"] += int(d.get("call_count") or 0)
        base["dynamic"]["make_closure_count"] += int(d.get("make_closure_count") or 0)
        base["dynamic"]["branch_taken"] += int(d.get("branch_taken") or 0)
        base["dynamic"]["branch_not_taken"] += int(d.get("branch_not_taken") or 0)
        base["dynamic"]["entry_calls"].update(d.get("entry_calls") or {})
        base["dynamic"]["total_opcodes"] += int(d.get("total_opcodes") or 0)

    def _sorted_counter(c: Counter) -> Dict[str, int]:
        return {str(k): int(v) for k, v in sorted(c.items(), key=lambda x: str(x[0]))}

    dyn = base["dynamic"]
    by_fn = {
        fn: _sorted_counter(counts)
        for fn, counts in sorted(dyn["opcode_by_function"].items())
    }
    type_dist = {
        key: _sorted_counter(counts)
        for key, counts in sorted(dyn["type_distributions"].items())
    }
    return {
        "schema_version": base["schema_version"],
        "workload": base["workload"],
        "workload_inputs": inputs,
        "vm_config": base["vm_config"],
        "notes": base["notes"],
        "dynamic": {
            "opcode_counts": _sorted_counter(dyn["opcode_counts"]),
            "opcode_by_function": by_fn,
            "type_distributions": type_dist,
            "seq_lengths": _sorted_counter(dyn["seq_lengths"]),
            "collection_sizes": _sorted_counter(dyn["collection_sizes"]),
            "map_lookup_count": dyn["map_lookup_count"],
            "map_sizes_observed": _sorted_counter(dyn["map_sizes_observed"]),
            "sha256_count": dyn["sha256_count"],
            "sha256_input_sizes": _sorted_counter(dyn["sha256_input_sizes"]),
            "map_seq_iterations": dyn["map_seq_iterations"],
            "fold_iterations": dyn["fold_iterations"],
            "call_count": dyn["call_count"],
            "make_closure_count": dyn["make_closure_count"],
            "branch_taken": dyn["branch_taken"],
            "branch_not_taken": dyn["branch_not_taken"],
            "entry_calls": _sorted_counter(dyn["entry_calls"]),
            "total_opcodes": dyn["total_opcodes"],
        },
    }

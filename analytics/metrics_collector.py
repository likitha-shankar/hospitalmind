"""Post-run metrics scraped from the world event log. Detection is string
matching on event text — events are the single audit trail."""

import re


def collect(world) -> dict:
    events = world.snapshot()["events"]
    esi_by_patient: dict = {}
    for e in events:
        m = re.search(r"patient (P\d+) assigned ESI (\d)", e)
        if m:
            esi_by_patient.setdefault(m.group(1), []).append(int(m.group(2)))

    conflict_markers = (
        "ADMIN OVERRIDE",
        "Escalated to admin",
        "diversion requested",
        "complains",
        "CRITICAL",
    )
    return {
        "patients_seen": len(world.patients),
        "esi_changes": {p: scores for p, scores in esi_by_patient.items() if len(set(scores)) > 1},
        "deteriorations": [e for e in events if "looks worse" in e],
        "conflict_events": [e for e in events if any(m in e for m in conflict_markers)],
        "lwbs_count": world.snapshot()["queue"]["lwbs_count"],
        "boarding_count": world.snapshot()["beds"]["boarding_count"],
        "tests_ordered": sum("Test ordered" in e for e in events),
    }


def format_report(metrics: dict, max_repeats: int) -> str:
    lines = [
        "=== SIMULATION REPORT ===",
        f"Patients: {metrics['patients_seen']}",
        f"ESI changed/disagreed: {len(metrics['esi_changes'])} patient(s) {metrics['esi_changes']}",
        f"Deterioration events: {len(metrics['deteriorations'])}",
        f"Conflict events: {len(metrics['conflict_events'])}",
        f"LWBS: {metrics['lwbs_count']}, boarding: {metrics['boarding_count']}, "
        f"tests ordered: {metrics['tests_ordered']}",
        f"Max same-action streak: {max_repeats} (loop-free means < 3)",
    ]
    for e in metrics["conflict_events"][:5]:
        lines.append(f"  conflict: {e}")
    return "\n".join(lines)

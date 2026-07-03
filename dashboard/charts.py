"""Server-rendered inline SVG charts for the dashboard.

Palette is validated (dataviz six checks, dark surface #0b1116):
categorical slots CYAN, GREEN, AMBER, VIOLET in fixed order — never cycled.
Marks: 2px lines, r>=4 end markers with 2px surface ring, hairline gridlines,
legend for >=2 series, selective end labels only.
"""

import html

# validated categorical palette (fixed slot order)
CAT = ["#2a9fd6", "#12a06c", "#c47f10", "#9a76ec"]
SURFACE = "#0b1116"
GRID = "#17242e"
TEXT = "#5d7480"
TEXT_STRONG = "#cfe3e0"
RED = "#ff4d5e"  # status: critical (deterioration, LWBS) — never a series color

W, H = 340, 130
PAD_L, PAD_R, PAD_T, PAD_B = 30, 46, 10, 18


def _scale(points, lo, hi, out_lo, out_hi):
    span = (hi - lo) or 1
    return [out_lo + (p - lo) / span * (out_hi - out_lo) for p in points]


def _polyline(ts, vs, t_max, v_max, color, name):
    xs = _scale(ts, 0, t_max, PAD_L, W - PAD_R)
    ys = _scale(vs, 0, v_max, H - PAD_B, PAD_T)
    pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in zip(xs, ys))
    end = (
        f"<circle cx='{xs[-1]:.1f}' cy='{ys[-1]:.1f}' r='6' fill='{SURFACE}'/>"
        f"<circle cx='{xs[-1]:.1f}' cy='{ys[-1]:.1f}' r='4' fill='{color}'>"
        f"<title>{html.escape(name)}: {vs[-1]:g}</title></circle>"
        f"<text x='{xs[-1] + 8:.1f}' y='{ys[-1] + 4:.1f}' fill='{TEXT_STRONG}' font-size='10'>{vs[-1]:g}</text>"
    )
    return (
        f"<polyline points='{pts}' fill='none' stroke='{color}' stroke-width='2' "
        f"stroke-linejoin='round' stroke-linecap='round'/>{end}"
    )


def _frame(v_max):
    rows = []
    for frac in (0.0, 0.5, 1.0):
        y = H - PAD_B - frac * (H - PAD_B - PAD_T)
        label = f"{v_max * frac:g}"
        rows.append(
            f"<line x1='{PAD_L}' y1='{y:.1f}' x2='{W - PAD_R}' y2='{y:.1f}' "
            f"stroke='{GRID}' stroke-width='1'/>"
            f"<text x='{PAD_L - 5}' y='{y + 3.5:.1f}' fill='{TEXT}' font-size='9' "
            f"text-anchor='end'>{label}</text>"
        )
    return "".join(rows)


def _legend(entries):
    chips = "".join(
        f"<span class='chip'><i style='background:{color}'></i>{html.escape(name)}</span>"
        for name, color in entries
    )
    return f"<div class='legend'>{chips}</div>"


def _svg(body):
    return (
        f"<svg viewBox='0 0 {W} {H}' preserveAspectRatio='none' "
        f"font-family='IBM Plex Mono, monospace'>{body}</svg>"
    )


def census_chart(history) -> str:
    if len(history) < 2:
        return "<p class='muted'>Collecting data…</p>"
    ts = [row["t"] for row in history]
    waiting = [row["waiting"] for row in history]
    occupied = [row["occupied"] for row in history]
    v_max = max(2, *waiting, *occupied)
    body = _frame(v_max)
    body += _polyline(ts, waiting, ts[-1], v_max, CAT[0], "Waiting")
    body += _polyline(ts, occupied, ts[-1], v_max, CAT[1], "In beds")
    return _svg(body) + _legend([("Waiting", CAT[0]), ("In beds", CAT[1])])


def fatigue_chart(history) -> str:
    if len(history) < 2:
        return "<p class='muted'>Collecting data…</p>"
    ts = [row["t"] for row in history]
    names = list(history[-1]["fatigue"])
    body = _frame(10)
    legend = []
    for i, name in enumerate(names[:4]):
        color = CAT[i]
        vs = [row["fatigue"].get(name, 0) for row in history]
        body += _polyline(ts, [round(v, 1) for v in vs], ts[-1], 10, color, name)
        legend.append((name.split()[-1], color))  # surname keeps chips short
    return _svg(body) + _legend(legend)


# -- patient journey timeline ---------------------------------------------------

PHASE_COLORS = {"waiting": CAT[2], "bed": CAT[0], "done": CAT[1], "left": RED}


def _phase(location: str) -> str:
    if location == "waiting_room":
        return "waiting"
    if location.startswith("bed"):
        return "bed"
    if "left" in location:
        return "left"
    if location in ("discharged",) or "admitted" in location:
        return "done"
    return "waiting"


def journey_chart(history, patients, deterioration_marks) -> str:
    if len(history) < 2:
        return "<p class='muted'>Collecting data…</p>"
    t_max = history[-1]["t"]
    row_h, bar_h, top = 24, 10, 8
    guids = [g for g in patients if any(g in row["locations"] for row in history)]
    if not guids:
        return "<p class='muted'>No patients yet</p>"
    height = top + row_h * len(guids) + 14
    x0, x1 = 46, W - 12

    def x_of(t):
        return x0 + t / (t_max or 1) * (x1 - x0)

    body = ""
    for r, guid in enumerate(guids):
        y = top + r * row_h
        body += (
            f"<text x='{x0 - 6}' y='{y + bar_h - 1}' fill='{TEXT_STRONG}' "
            f"font-size='10' text-anchor='end'>{guid}</text>"
        )
        segments, start, phase = [], None, None
        for row in history:
            loc = row["locations"].get(guid)
            p = _phase(loc) if loc else None
            if p != phase:
                if phase is not None:
                    segments.append((start, row["t"], phase))
                start, phase = row["t"], p
        if phase is not None:
            segments.append((start, t_max, phase))
        for s, e, p in segments:
            if p is None:
                continue
            xa, xb = x_of(s), max(x_of(e), x_of(s) + 2)
            body += (
                f"<rect x='{xa:.1f}' y='{y}' width='{xb - xa - 2:.1f}' height='{bar_h}' "
                f"rx='3' fill='{PHASE_COLORS[p]}'><title>{guid}: {p} "
                f"t={s:.0f}–{e:.0f} min</title></rect>"
            )
        for t, pid in deterioration_marks:
            if pid == guid:
                body += (
                    f"<text x='{x_of(t):.1f}' y='{y + bar_h + 9}' fill='{RED}' "
                    f"font-size='9' text-anchor='middle'>▼<title>deteriorated t={t:.0f}</title></text>"
                )
    svg = (
        f"<svg viewBox='0 0 {W} {height}' preserveAspectRatio='none' "
        f"font-family='IBM Plex Mono, monospace'>{body}</svg>"
    )
    return svg + _legend(
        [("Waiting", CAT[2]), ("In bed", CAT[0]), ("Done", CAT[1]), ("LWBS", RED)]
    )


# -- ESI accuracy reveal ------------------------------------------------------------

def expected_esi(actual_severity: int) -> int:
    """Map hidden severity 1-10 to the ESI 1-5 a perfect triage would assign."""
    return {10: 1, 9: 1, 8: 2, 7: 2, 6: 3, 5: 3, 4: 4, 3: 4, 2: 5, 1: 5}[actual_severity]


def esi_accuracy_chart(patients) -> str:
    """Dumbbell per FINISHED patient: assigned ESI vs severity-implied ESI.
    Ground truth is only revealed post-journey — this is the observer view,
    never fed back to agents."""
    finished = [
        p for p in patients.values()
        if p.public_data.get("esi_score")
        and _phase(p.public_data["location"]) in ("done", "left")
    ]
    if not finished:
        return "<p class='muted'>Revealed when a triaged patient's journey ends</p>"
    row_h, top = 24, 10
    height = top + row_h * len(finished) + 16
    x0, x1 = 46, W - 16

    def x_of(esi):
        return x0 + (esi - 1) / 4 * (x1 - x0)

    body = "".join(
        f"<text x='{x_of(v):.1f}' y='{height - 3}' fill='{TEXT}' font-size='9' "
        f"text-anchor='middle'>ESI {v}</text>"
        for v in range(1, 6)
    )
    for r, p in enumerate(finished):
        y = top + r * row_h + 6
        assigned = p.public_data["esi_score"]
        truth = expected_esi(p.private_data["actual_severity"])
        xa, xt = x_of(assigned), x_of(truth)
        miss = abs(assigned - truth) >= 2
        body += (
            f"<text x='{x0 - 6}' y='{y + 4}' fill='{TEXT_STRONG}' font-size='10' "
            f"text-anchor='end'>{p.guid}</text>"
            f"<line x1='{xa:.1f}' y1='{y}' x2='{xt:.1f}' y2='{y}' "
            f"stroke='{RED if miss else GRID}' stroke-width='2'/>"
            f"<circle cx='{xa:.1f}' cy='{y}' r='6' fill='{SURFACE}'/>"
            f"<circle cx='{xa:.1f}' cy='{y}' r='4' fill='{CAT[0]}'>"
            f"<title>{p.guid} assigned ESI {assigned}</title></circle>"
            f"<circle cx='{xt:.1f}' cy='{y}' r='6' fill='{SURFACE}'/>"
            f"<circle cx='{xt:.1f}' cy='{y}' r='4' fill='{CAT[2]}'>"
            f"<title>{p.guid} true acuity ESI {truth} "
            f"({html.escape(p.private_data['actual_condition'])})</title></circle>"
        )
    svg = (
        f"<svg viewBox='0 0 {W} {height}' preserveAspectRatio='none' "
        f"font-family='IBM Plex Mono, monospace'>{body}</svg>"
    )
    return svg + _legend([("Assigned", CAT[0]), ("True acuity", CAT[2])])

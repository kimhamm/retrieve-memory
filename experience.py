"""Illustrative reactions to fictional events, never patient survey data."""
from demo_flow import counters


def curve(steps, frames, claim, through):
    events = [(i, steps[si]["items"][n-1][0]) for i, (si, n) in enumerate(frames)
              if steps[si]["req"] == claim]
    y, baseline = 19, 19
    points = [(8, y, "")]
    for j, (i, kind) in enumerate(events, 1):
        if i > through:
            break
        if kind == "deny":
            baseline += 15
            y = baseline + 6
        elif kind == "ask":
            baseline += 5
            y = baseline + 14
        elif kind == "approve":
            y = 10 if baseline <= 24 else 38
        elif kind not in ("learned", "badge"):
            y = max(baseline, y - 7) if y > baseline else y
        points.append((8 + round(584*j/len(events)), y, kind))
    return points


def trace(points, previous=False):
    x, y, _ = points[0]
    path = f"M{x} {y}"
    markers = []
    for nx, ny, kind in points[1:]:
        mid = (x + nx) / 2
        path += f" C{mid} {y} {mid} {ny} {nx} {ny}"
        x, y = nx, ny
        if kind == "deny":
            markers.append(f'<path d="M{x-4} {y-4}l8 8m0 -8l-8 8" stroke="currentColor" stroke-width="3"/>')
        elif kind == "ask":
            markers.append(f'<circle cx="{x}" cy="{y}" r="4" fill="var(--paper)" stroke="currentColor" stroke-width="2.5"/>')
    if not previous and points[-1][2] not in ("ask", "deny"):
        markers.append(f'<circle cx="{x}" cy="{y}" r="5" fill="currentColor"/>')
    style = 'class="prior" stroke-dasharray="5 4"' if previous else 'class="present"'
    return (f'<g {style}><path d="{path}" fill="none" stroke="currentColor" stroke-width="3"/>'
            + "".join(markers) + "</g>")


def chart(steps, frames, index, ko):
    def t(en, kr):
        return kr if ko else en
    si, n = frames[index]
    req = steps[si]["req"]
    done = index == len(frames)-1 or steps[frames[index+1][0]]["req"] != req
    points = curve(steps, frames, req, index)
    y = points[-1][1]
    mouth = 23 if y < 30 else 16 if y < 46 else 9
    mood = t("Relaxed", "안도") if mouth == 23 else t("Neutral", "보통") if mouth == 16 else t("Concerned", "걱정")
    face = (f'<svg class="mood" role="img" aria-label="{mood}" viewBox="0 0 26 26" fill="none" stroke="currentColor" stroke-width="1.8">'
            '<circle cx="13" cy="13" r="12"/><path d="M9 9v2m8-2v2" stroke-linecap="round"/>'
            f'<path d="M8 16Q13 {mouth} 18 16" stroke-linecap="round"/></svg>')
    prior = trace(curve(steps, frames, 1, index), True) if req == 2 else ""
    name = t("Patient experience", "환자 경험")
    note = t("Illustration, not survey data", "가상 연출 · 설문 결과 아님")
    legend = t("× Denial　○ Patient request", "× 거절　○ 환자 요청")
    comparison = t("First claim", "첫 사례") if prior else ""
    current = t("Second claim", "두 번째 사례") if prior else t("First claim", "첫 사례")
    axis = t("Claim progress", "청구 진행률")
    footer = ""
    if done:
        c = counters(steps, si, n)
        summary = (t("Approved after four patient interruptions.", "승인까지 환자가 네 번 응답해야 했습니다.")
                   if req == 1 else t("Same outcome. A very different experience.", "두 건 모두 승인됐지만, 환자 경험은 달랐습니다."))
        footer = f'<div class="xp-summary"><b>{summary}</b>'
        for i, label in enumerate((t("Denials", "거절"), t("Interruptions", "환자 개입"))):
            value = str(c[1][i]) + (f" → {c[2][i]}" if req == 2 else "")
            footer += f'<span>{label} <strong>{value}</strong></span>'
        footer += "</div>"
    return (f'<section class="experience"><div class="xp-head">{face}<b>{name}</b><small>{note}</small></div>'
            f'<div class="xp-key"><span>{legend}</span>'
            + (f'<span class="xp-old">{comparison}</span>' if prior else "")
            + f'<span class="xp-now">{current}</span></div>'
            f'<svg class="xp-plot" role="img" aria-label="{name}" viewBox="0 0 600 98" preserveAspectRatio="none">'
            '<path d="M8 19H592 M8 49H592 M8 79H592" stroke="var(--line)"/>'
            f'{prior}{trace(points)}</svg><div class="xp-axis">{axis} →</div>{footer}</section>')

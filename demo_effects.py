"""Presentation effects for scripted messages and the final approval."""
import html
import random
import re


def stream_message(markup, playing):
    # Translate the complete message first. Only the latest line gets a reveal.
    match = re.search(r"<span class='speech'>([^<]*)</span>", markup)
    if not playing or not match:
        return markup, 0
    text = html.unescape(match[1])
    interval = min(24, 1150 / max(1, len(text)))
    letters = "".join(f'<span style="animation-delay:{round(i*interval)}ms">{html.escape(c)}</span>'
                      for i, c in enumerate(text))
    body = f'<span class="typing" aria-label="{html.escape(text)}"><span aria-hidden="true">{letters}</span></span>'
    return markup[:match.start()] + body + markup[match.end():], len(text)*interval/1000 + 0.6


def confetti():
    rng = random.Random(42)
    colors = ["#0d9488", "#f4ba42", "#51d7b1", "#e88773", "#5395d5"]
    parts = ['<div class="celebrate" aria-hidden="true">']
    for side in (1, -1):
        for _ in range(48):
            x = rng.randint(8, 68)*side
            y = rng.randint(40, 87)
            parts.append(f'<i style="left:{0 if side == 1 else 100}%;--x:{x}vw;--y:-{y}vh;'
                         f'--spin:{rng.randint(360,1100)*side}deg;background:{rng.choice(colors)};'
                         f'animation-delay:{rng.randrange(100,480)}ms;animation-duration:{rng.randrange(1800,2850)}ms"></i>')
    return "".join(parts) + "</div>"

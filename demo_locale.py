"""Localize demo text without modifying events, document files or HTML attributes."""
import html
import json
import re
from pathlib import Path

KO = json.loads(Path(__file__).with_name("ko.json").read_text())


PHASES = {"Initial appeal": "첫 신청", "Denial": "거절 대응", "Records": "자료 수집",
          "Call insurer": "보험사 통화", "Fax": "팩스 전송", "Consent": "환자 동의"}


def korean(text):
    if text in PHASES:
        return PHASES[text]
    if text in KO:
        return KO[text]
    if text.endswith("▍"):
        return korean(text[:-1]) + "▍"
    if m := re.fullmatch(r"(.+) · (\d+) of (\d+)", text):
        return f"{korean(m[1])} · {m[2]} / {m[3]}"
    if m := re.fullmatch(r"Ask #(\d+)", text):
        return f"환자 요청 {m[1]}회차"
    if m := re.fullmatch(r"Agent → patient · Ask #(\d+)", text):
        return f"에이전트 → 환자 · {m[1]}차 요청"
    if m := re.fullmatch(r"(\d+) learned", text):
        return f"학습 {m[1]}건"
    if m := re.fullmatch(r"Appeal deadline (.+)", text):
        return f"이의신청 기한 {m[1]}"
    if m := re.fullmatch(r"Uploading… (.+)", text):
        return f"업로드 중… {m[1]}"
    if m := re.fullmatch(r"(\d+) simulated patients · First-appeal wins with memory (\S+) · without (\S+)", text):
        return f"가상 환자 {m[1]}명 · 첫 이의신청 승인 건수   메모리 사용 {m[2]} · 미사용 {m[3]}"
    return text


def korean_html(markup):
    def translate(match):
        raw = match[0]
        value = html.unescape(raw.strip())
        translated = korean(value)
        if not value or value == translated:
            return raw
        return raw.replace(raw.strip(), html.escape(translated))
    return re.sub(r"<div class='letter'>.*?</div>|<[^>]*>|[^<\n]+",
                  lambda m: m[0] if m[0].startswith("<") else translate(m), markup, flags=re.S)

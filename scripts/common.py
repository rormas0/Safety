"""공통 도우미: 파일 경로, JSON 읽기/쓰기, 텍스트 정규화, 날짜."""
import hashlib
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
KST = timezone(timedelta(hours=9))


def today() -> str:
    """한국 시간 기준 오늘 날짜 (YYYY-MM-DD)."""
    return datetime.now(KST).strftime("%Y-%m-%d")


def load(name, default=None):
    p = DATA / name
    if not p.exists():
        return default
    return json.loads(p.read_text(encoding="utf-8"))


def save(name, obj):
    (DATA / name).write_text(json.dumps(obj, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def norm(text: str) -> str:
    """공백을 모두 지운 비교용 문자열. 줄바꿈·띄어쓰기 차이만으로 '바뀜'으로 보지 않게 한다."""
    return re.sub(r"\s+", "", text or "")


def thash(text: str) -> str:
    return hashlib.sha1(norm(text).encode("utf-8")).hexdigest()[:12]


def ymd(s) -> str | None:
    """'20261208' → '2026-12-08'."""
    s = str(s or "").strip()
    if re.fullmatch(r"\d{8}", s):
        return f"{s[:4]}-{s[4:6]}-{s[6:]}"
    return s or None

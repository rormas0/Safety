"""data/*.json 과 site/template.html 로 public/index.html 을 만든다 (외부 접속 없음)."""
import json
import sys

from common import ROOT, load, save, thash, today

LAW_STYLE = {"sa": "", "sar": "", "sas": "", "ksr": "ks", "jc": "jc", "jcr": "jc"}


def fmt(d):
    return d.replace("-", ".") if d else "확인 필요"


def law_meta(key, law):
    n_art, n_ann = len(law["articles"]), len(law.get("annexes", []))
    base = f"{law['kind']} · 공포 {fmt(law.get('promulgated'))} · 시행 {fmt(law.get('effective'))} (현행)"
    if not n_art:
        warn = "아직 법제처 API에서 본문을 받아 오지 않았어요. 다음 자동 갱신 때 채워집니다."
    elif law.get("annexMode") == "auto":
        warn = (f"본문 {n_art}개 조문과 별표 {n_ann}개를 법제처 Open API로 자동으로 받아 옵니다(부칙·서식 제외). "
                "별표는 API 글을 그대로 옮겨 표가 깨질 수 있으니 ‘원문 별표 보기’로 확인하세요. "
                "쉬운 설명은 자주 찾는 조문에만 있어요.")
    elif n_ann:
        warn = (f"본문 {n_art}개 조문과 별표 {n_ann}개를 수록했습니다(부칙 제외). 별표는 원문 별표 파일에서 옮겼고, "
                "표로 된 별표는 줄글로 풀어 썼습니다. 표 모양 그대로 보려면 ‘원문 별표 보기’를 이용하세요.")
    else:
        warn = f"본문 {n_art}개 조문을 수록했습니다(부칙 제외)."
    warn += " 공포됐지만 아직 시행 전인 개정(시행예정)은 들어 있지 않으니 국가법령정보센터에서 확인하세요."
    return {"name": law["name"], "short": law["short"], "cls": LAW_STYLE.get(key, ""),
            "meta": base, "warn": warn, "checkedAt": law.get("checkedAt") or "확인 필요"}


def main():
    t = today()
    laws, kid = load("laws.json"), load("kid.json", {})
    guides, auto = load("guides.json", []), load("admrul_auto.json", {"items": []})
    state = load("state.json", {"status": "no_key", "lastRun": None})

    review = []
    out_laws = {}
    for key, law in laws.items():
        arts, anns = [], []
        for src, dst in ((law["articles"], arts), (law.get("annexes", []), anns)):
            for a in src:
                rec = dict(a, law=key)
                k = kid.get(f"{key}|{a['no']}")
                rec["kid"] = k["kid"] if k else None
                if k and k.get("hash") and k["hash"] != thash(a["text"]):
                    rec["kidStale"] = a.get("changedAt") or law.get("checkedAt") or "최근"
                    review.append(f"{law['short']} {a['no']} — 원문 변경, 쉬운 설명 재검토")
                if not k and not law.get("kidPartial"):
                    review.append(f"{law['short']} {a['no']} — 쉬운 설명 없음")
                if a.get("outdatedAt"):
                    rec["textOutdated"] = a["outdatedAt"]
                    review.append(f"{law['short']} {a['no']} — 별표 변경, 본문 다시 옮기기 필요")
                dst.append(rec)
        out_laws[key] = {"articles": arts, "annexes": anns}

    docs = []
    for d in guides + auto.get("items", []):
        d = dict(d)
        if d.get("status") in ("현행", "시행예정") and d.get("effectiveDate"):
            d["status"] = "시행예정" if d["effectiveDate"] > t else "현행"
        docs.append(d)

    site = {
        "builtAt": t,
        "guides": docs,
        "laws": out_laws,
        "lawsMeta": {k: law_meta(k, v) for k, v in laws.items()},
    }
    api = {"ok": "정상", "partial": "일부 실패", "error": "실패", "no_key": "인증값 미설정(기존 데이터 사용)"}
    html = (ROOT / "site" / "template.html").read_text(encoding="utf-8")
    payload = json.dumps(site, ensure_ascii=False).replace("</", "<\\/")
    html = (html.replace("__SITE_DATA__", payload)
                .replace("__UPDATED__", state.get("lastRun") or "아직 없음")
                .replace("__APISTATE__", api.get(state.get("status"), "확인 필요")))
    out = ROOT / "public"
    out.mkdir(exist_ok=True)
    (out / "index.html").write_text(html, encoding="utf-8")
    (out / ".nojekyll").write_text("")
    save("review_needed.json", {"builtAt": t, "items": review})
    print(f"public/index.html 생성: 지침 {len(docs)}건, 법령 {len(out_laws)}개, 재검토 필요 {len(review)}건")
    return 0


if __name__ == "__main__":
    sys.exit(main())

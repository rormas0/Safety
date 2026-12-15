"""법제처 국가법령정보 공동활용 Open API로 데이터를 갱신한다.

- 법령 본문(산업안전보건법, 중대재해처벌법, 같은 법 시행령)과 시행령 별표 변경 여부
- 고용노동부 소관 현행 행정규칙(훈령·예규·고시 등) 목록

환경변수 LAW_OC 에 법제처 Open API 인증값(OC)이 있어야 한다. 없으면 아무것도 바꾸지 않고
상태만 기록한 뒤 정상 종료한다(사이트는 기존 데이터로 계속 만들어진다).

API 요청 형식은 open.law.go.kr 의 공식 가이드(lawService.do target=law, lawSearch.do target=admrul)를
따랐다. 실제 응답은 이 저장소에서 처음 실행될 때 확인된다.
"""
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

from common import load, norm, save, thash, today, ymd

BASE = "https://www.law.go.kr/DRF"
MOEL_ORG = "1492000"  # 고용노동부 기관코드. 결과는 소관부처명으로 한 번 더 거른다.
MIN_TRUSTED_ROWS = 100
UA = {"User-Agent": "labor-guide-updater/1.0 (+github actions)"}


class ApiError(Exception):
    pass


def call(path, **params):
    params = {"OC": os.environ["LAW_OC"], "type": "JSON", **params}
    url = f"{BASE}/{path}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers=UA)
    body = None
    for attempt, wait in enumerate((0, 10, 30, 60)):  # 일시적인 접속 실패는 기다렸다가 다시 시도
        time.sleep(wait)
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                body = r.read().decode("utf-8", "replace")
            break
        except urllib.error.HTTPError as e:
            if e.code < 500 or attempt == 3:
                raise ApiError(f"HTTP {e.code} ({path}) — 인증값·등록 IP·승인 상태를 확인하세요") from e
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            if attempt == 3:
                raise ApiError(f"접속 실패 ({path}): {getattr(e, 'reason', e)}") from e
    time.sleep(1.0)  # 서버에 부담을 주지 않도록 천천히
    try:
        return json.loads(body)
    except json.JSONDecodeError:
        # 인증 실패 등은 JSON이 아닌 안내 문구로 오는 경우가 있다
        raise ApiError(f"JSON이 아닌 응답 ({path}): {body[:200]}")


def as_list(x):
    if x is None:
        return []
    return x if isinstance(x, list) else [x]


def lines_of(x):
    """'목내용'처럼 문자열 또는 문자열 목록으로 오는 값을 줄 목록으로."""
    out = []
    for v in as_list(x):
        if isinstance(v, list):
            out += lines_of(v)
        elif v:
            out += [s.strip() for s in str(v).split("\n") if s.strip()]
    return out


def text_of(x):
    """문자열 또는 (중첩) 목록으로 오는 값을 여러 줄 문자열로."""
    return "\n".join(lines_of(x)).strip()


ART_HEAD = re.compile(r"^제\d+조(의\d+)?\s*(\([^)]*\))?\s*")


def article_text(u):
    """조문단위 하나를 사이트에서 쓰는 줄글로 만든다."""
    out = []
    head = text_of(u.get("조문내용"))
    head = ART_HEAD.sub("", head, count=1).strip()
    if head:
        out.append(head)
    for p in as_list(u.get("항")):
        if isinstance(p, dict):
            out += lines_of(p.get("항내용"))
            for h in as_list(p.get("호")):
                if isinstance(h, dict):
                    out += lines_of(h.get("호내용"))
                    for m in as_list(h.get("목")):
                        out += lines_of(m.get("목내용") if isinstance(m, dict) else m)
    return "\n".join(re.sub(r"[ \t]+", " ", l) for l in out).strip()


def parse_law(j):
    root = j.get("법령") or j
    info = root.get("기본정보", {})
    arts, ch, pyeon, jang = [], None, None, None
    for u in as_list((root.get("조문") or {}).get("조문단위")):
        kind = u.get("조문여부")
        body = text_of(u.get("조문내용"))
        if kind == "전문":
            first = re.sub(r"\s+", " ", body.split("\n")[0].strip()) if body else ""
            first = re.sub(r"\s*<[^>]*>\s*$", "", first)  # 끝의 <개정 …> 표시 제거
            if re.match(r"^제\d+편", first):
                pyeon, jang = first, None
            elif re.match(r"^제\d+장", first):
                jang = first
            ch = " · ".join(x for x in (pyeon, jang) if x) or ch
            continue
        no = str(int(u.get("조문번호")))
        br = str(u.get("조문가지번호") or "").strip()
        if br and br not in ("0", "00"):
            no += "의" + str(int(br))
        rec = {"no": no, "title": text_of(u.get("조문제목")), "text": article_text(u)}
        if ch:
            rec["ch"] = ch
        arts.append(rec)
    annex, annex_full = {}, []
    for b in as_list((root.get("별표") or {}).get("별표단위")):
        if (b.get("별표구분") or "별표") != "별표":
            continue
        n = str(int(b.get("별표번호") or 0))
        br = str(b.get("별표가지번호") or "").strip()
        if br and br not in ("0", "00"):
            n += "의" + str(int(br))
        annex["별표" + n] = thash(text_of(b.get("별표내용"))) + "|" + norm(text_of(b.get("별표제목")))[:60]
        annex_full.append({"no": "별표" + n, "title": text_of(b.get("별표제목")), "text": text_of(b.get("별표내용"))})
    return {
        "promulgated": ymd(info.get("공포일자")),
        "effective": ymd(info.get("시행일자")),
        "articles": arts,
        "annexHashes": annex,
        "annexFull": annex_full,
    }


def update_laws(laws, kid, log):
    t = today()
    for key, law in laws.items():
        new = parse_law(call("lawService.do", target="law", ID=law["lawId"]))
        if not new["articles"]:
            raise ApiError(f"{law['name']}: 조문을 하나도 읽지 못했습니다(응답 형식 확인 필요)")
        same_version = (new["promulgated"], new["effective"]) == (law.get("promulgated"), law.get("effective"))
        first_time = not law["articles"]  # 새로 추가한 법령: 처음 받은 본문을 기준으로 삼는다
        old = {a["no"]: a for a in law["articles"]}
        merged, changed = [], 0
        for a in new["articles"]:
            o = old.get(a["no"])
            if o and norm(o["text"]) == norm(a["text"]):
                a["text"] = o["text"]  # 같은 내용이면 기존 줄바꿈 유지
                if o.get("changedAt"):
                    a["changedAt"] = o["changedAt"]
            elif first_time or (same_version and not law.get("apiBaseline")):
                # 처음 API로 받을 때: 같은 판(공포일·시행일 동일)이면 글자 모양 차이일 뿐이므로
                # 바뀜으로 보지 않고, 쉬운 설명 기준 해시도 새 글에 맞춘다.
                k = f"{key}|{a['no']}"
                if k in kid:
                    kid[k]["hash"] = thash(a["text"])
            else:
                a["changedAt"] = t
                changed += 1
            merged.append(a)
        # 쉬운 설명을 원문보다 먼저 써 둔 경우(hash 없음): 지금 원문을 기준으로 삼는다
        for a in merged:
            k = kid.get(f"{key}|{a['no']}")
            if k and not k.get("hash"):
                k["hash"] = thash(a["text"])
        if law.get("annexMode") == "auto":
            # 별표를 API 글 그대로 싣는다(표가 깨질 수 있어 화면에 안내가 붙는다)
            law["annexes"] = [dict(x, autoText=True) for x in new["annexFull"] if x["title"]]
            law["annexHashes"] = new["annexHashes"]
        # 사람이 옮긴 별표: 본문은 유지하고, 바뀌었는지만 감시한다
        stored = law.setdefault("annexHashes", {})
        for an in law.get("annexes", []):
            h = new["annexHashes"].get(an["no"])
            if h is None:
                continue
            if an["no"] not in stored or (same_version and not law.get("apiBaseline")):
                stored[an["no"]] = h
            elif stored[an["no"]] != h and not an.get("outdatedAt"):
                an["outdatedAt"] = t
                changed += 1
        law.update(articles=merged, promulgated=new["promulgated"], effective=new["effective"],
                   checkedAt=t, apiBaseline=True, source="법제처 국가법령정보 Open API")
        log.append(f"{law['name']}: 조문 {len(merged)}개, 바뀐 항목 {changed}개")


KIND = {"훈령": "훈령", "예규": "예규", "고시": "고시", "지침": "지침", "공고": "공고"}
CAT_RULES = [
    ("산업안전", ["산업안전", "위험성평가", "안전보건", "유해", "화학물질", "석면", "건설업체의 산업재해", "산업재해예방", "작업환경", "보건관리", "전기재해", "중대재해", "안전인증", "안전검사", "산업재해통계"]),
    ("산재보험", ["산재보험", "산업재해보상", "요양급여", "간병", "보상기준", "진폐"]),
    ("고용보험", ["고용보험", "실업급여", "구직급여", "완납증명", "보험료"]),
    ("직업능력개발", ["직업능력", "훈련", "자격"]),
    ("근로기준", ["근로감독", "노동감독", "근로기준", "최저임금", "임금", "체불", "근로시간", "퇴직"]),
]


def num(n):
    n = str(n or "").strip()
    return (n if n.startswith("제") else f"제{n}호") if n else None


def category(title):
    for cat, words in CAT_RULES:
        if any(w in title for w in words):
            return cat
    return "고용·노동정책"


def find_by_title(title, log):
    """전체 목록에 없을 때 제목으로 한 번 더 찾는다(목록 색인이 늦게 반영되는 경우 대비)."""
    try:
        j = call("lawSearch.do", target="admrul", query=title, nw="1", display="20")
    except ApiError:
        return None
    root = next((v for v in j.values() if isinstance(v, dict)), j)
    cands = [r for r in as_list(root.get("admrul")) if isinstance(r, dict)]
    for r in cands:
        if norm(r.get("행정규칙명")) == norm(title):
            return r
    log.append(f"제목 재검색 실패 '{title}': 받은 결과 " +
               "; ".join(f"{r.get('행정규칙명')}({r.get('소관부처명')},{r.get('현행연혁구분')})" for r in cands[:5]))
    return None


def kind_of(raw):
    """'고용노동부고시', '환경부고시,고용노동부고시' → '고시'."""
    raw = raw or ""
    for k in ("훈령", "예규", "고시", "지침", "공고"):
        if k in raw:
            return k
    return raw or "행정규칙"


def fetch_admrul(log):
    items, page = [], 1
    while page <= 40:
        j = call("lawSearch.do", target="admrul", org=MOEL_ORG, nw="1", display="100", page=str(page), sort="ddes")
        root = next((v for v in j.values() if isinstance(v, dict)), j)
        rows = as_list(root.get("admrul"))
        rows = [r for r in rows if isinstance(r, dict)]
        items += rows
        total = int(str(root.get("totalCnt") or 0) or 0)
        if not rows or len(items) >= total:
            break
        page += 1
    moel = [r for r in items if "고용노동부" in (r.get("소관부처명") or "")]
    log.append(f"고용노동부 현행 행정규칙: {len(moel)}건 (전체 응답 {len(items)}건)")
    if not moel:
        raise ApiError("고용노동부 행정규칙을 하나도 받지 못했습니다(기관코드·응답 형식 확인 필요)")
    return moel


def update_guides(guides, auto, log):
    t = today()
    rows = fetch_admrul(log)
    by_title = {norm(r.get("행정규칙명")): r for r in rows}
    by_rule = {str(r.get("행정규칙ID")): r for r in rows if r.get("행정규칙ID")}
    # 고용노동부 현행 행정규칙은 수백 건이다. 너무 적게 왔다면 응답이 잘렸을 수 있으므로
    # 목록에 없다는 이유로 '폐지 가능'이라고 표시하지 않는다.
    trust_missing = len(rows) >= MIN_TRUSTED_ROWS
    if not trust_missing:
        log.append(f"받은 목록이 {len(rows)}건뿐이라, 목록에 없는 문서를 '확인 필요'로 바꾸지 않았어요.")
    curated_titles = set()
    for d in guides:
        if not str(d.get("sourceName", "")).startswith("법제처"):
            continue  # 게시판 수동 등록 자료는 API 대상이 아님
        curated_titles.add(norm(d["title"]))
        r = by_title.get(norm(d["title"])) or find_by_title(d["title"], log)
        if r and r.get("행정규칙ID"):
            d["ruleId"] = str(r.get("행정규칙ID"))
        if not r and d.get("ruleId") in by_rule:
            # 같은 규칙(행정규칙ID)의 다른 판이 목록에 있다
            rr = by_rule[d["ruleId"]]
            curated_titles.add(norm(rr.get("행정규칙명")))
            if (ymd(rr.get("발령일자")) or "") <= (d.get("issuedDate") or ""):
                # 목록 쪽이 더 옛날 판: 목록 반영이 늦은 것으로 보고 우리 판을 유지
                d["status"] = "현행"
                d["statusNote"] = (f"{t} 확인: 법제처 목록에는 아직 이전 판(‘{rr.get('행정규칙명')}’, "
                                   f"{ymd(rr.get('발령일자'))})이 현행으로 남아 있어요. 최신 판은 원문 링크에서 확인하세요.")
                d["collectedAt"] = t
                continue
            r = rr  # 목록 쪽이 더 새 판이면 그 판으로 갱신
        if not r and (d.get("effectiveDate") or "") > t:
            continue  # 아직 시행 전인 규칙은 현행 목록에 없을 수 있다
        if not r and not trust_missing:
            continue  # 목록이 너무 적게 왔으면 '없음'을 믿지 않는다
        if not r:
            d["status"] = "확인 필요"
            d["statusNote"] = f"{t} 법제처 현행 목록에서 찾을 수 없음 — 폐지되었거나 제목이 바뀌었을 수 있어요. 원문을 확인하세요."
            continue
        seq = str(r.get("행정규칙일련번호"))
        if seq != str(d["id"]):
            d["statusNote"] = (f"{t} 새 발령을 확인함({ymd(r.get('발령일자'))}). "
                               "요약·쉬운 설명은 이전 판 기준이라 다시 확인이 필요해요.")
            d["revised"] = t
        d.update(
            id=seq,
            number=num(r.get("발령번호")) or d.get("number"),
            issuedDate=ymd(r.get("발령일자")) or d.get("issuedDate"),
            effectiveDate=ymd(r.get("시행일자")) or d.get("effectiveDate"),
            revisionType=r.get("제개정구분명") or d.get("revisionType"),
            sourceUrl=f"https://www.law.go.kr/admRulInfoP.do?admRulSeq={seq}",
            collectedAt=t,
            method="법제처 Open API 자동 확인",
        )
        d["status"] = "현행"  # 시행일이 미래면 build.py가 '시행예정'으로 바꾼다
    new_auto = []
    for key, r in by_title.items():
        if key in curated_titles:
            continue
        title = (r.get("행정규칙명") or "").strip()
        seq = str(r.get("행정규칙일련번호"))
        new_auto.append({
            "id": seq,
            "title": title,
            "docType": kind_of(r.get("행정규칙종류")),
            "category": category(title),
            "categoryAuto": True,
            "issuer": "고용노동부",
            "department": None,
            "number": num(r.get("발령번호")),
            "revisionType": r.get("제개정구분명"),
            "issuedDate": ymd(r.get("발령일자")),
            "effectiveDate": ymd(r.get("시행일자")),
            "postedDate": None,
            "status": "현행",
            "statusNote": "법제처 현행 행정규칙 목록에서 자동 수집 (분야는 제목 낱말로 자동 분류)",
            "summary": None,
            "summaryBasis": None,
            "kidExplain": None,
            "sourceName": "법제처 국가법령정보센터 (행정규칙)",
            "sourceUrl": f"https://www.law.go.kr/admRulInfoP.do?admRulSeq={seq}",
            "collectedAt": t,
            "method": "법제처 Open API 자동 수집",
        })
    auto.update(checkedAt=t, items=new_auto)
    log.append(f"자동 수집 문서 {len(new_auto)}건, 직접 정리한 문서 {len(curated_titles)}건 확인")


def main():
    state = {"lastRun": today(), "status": "no_key", "log": []}
    if not os.environ.get("LAW_OC"):
        state["message"] = "LAW_OC 인증값이 없어 법제처 API를 호출하지 않았어요. 기존 데이터를 그대로 사용합니다."
        print("::warning::" + state["message"])
        save("state.json", state)
        return 0
    laws, kid = load("laws.json"), load("kid.json", {})
    guides, auto = load("guides.json", []), load("admrul_auto.json", {"items": []})
    log = state["log"]
    errors = []
    try:
        update_laws(laws, kid, log)
        save("laws.json", laws)
        save("kid.json", kid)
    except Exception as e:  # 형식이 예상과 달라도 사이트 배포는 계속한다
        errors.append(f"법령 갱신 실패: {type(e).__name__}: {e}")
    try:
        update_guides(guides, auto, log)
        save("guides.json", guides)
        save("admrul_auto.json", auto)
    except Exception as e:
        errors.append(f"행정규칙 갱신 실패: {type(e).__name__}: {e}")
    state["status"] = "ok" if not errors else ("partial" if log else "error")
    state["message"] = " / ".join(errors) if errors else "정상 갱신"
    for line in log + errors:
        print(line)
    for e in errors:
        print("::warning::" + e)
    save("state.json", state)
    return 0  # 실패해도 기존 데이터로 사이트는 계속 배포한다


if __name__ == "__main__":
    sys.exit(main())

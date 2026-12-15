# 노동 지침 찾기 (Safety)

고용노동부 지침·행정규칙, 산업안전보건법, 중대재해처벌법과 같은 법 시행령(별표 1~5 포함)을 한곳에서 검색하는 사이트입니다.
검색하면 조문마다 **12살 눈높이 쉬운 설명**과 **원문**이 나란히 나옵니다.

> ⚠ 요약과 쉬운 설명은 참고용이며 법률 자문이나 정부의 공식 해석이 아닙니다. 정확한 내용은 항상 원문(국가법령정보센터)을 기준으로 하세요.
> 이 사이트는 정부 공식 사이트가 아닙니다.

## 어떻게 자동으로 갱신되나요?

GitHub Actions가 **매일 한국 시간 오전 6시 17분**에 아래 순서로 실행합니다(`.github/workflows/update.yml`).

1. `scripts/update.py` — 법제처 국가법령정보 공동활용 Open API를 호출합니다.
   - 법령 본문: 산업안전보건법(ID 001766), 중대재해처벌법(013993), 같은 법 시행령(014159)
   - 시행령 별표: 본문은 사람이 옮긴 것을 유지하고, **바뀌었는지만 감시**합니다.
   - 고용노동부 소관 현행 행정규칙 목록(훈령·예규·고시 등)
2. `scripts/build.py` — `data/*.json`과 `site/template.html`로 `public/index.html`을 만듭니다.
3. 바뀐 데이터는 저장소에 다시 기록하고, `public/`을 GitHub Pages로 배포합니다.

### 바뀐 내용은 이렇게 표시돼요

| 상황 | 사이트 표시 |
| --- | --- |
| 조문 원문이 바뀜 | 원문은 새 내용으로 바뀌고, 쉬운 설명에 “원문이 바뀌어 다시 확인 필요” 경고 |
| 별표가 바뀜 | 기존 내용 위에 “이 별표가 바뀌었어요, 원문 별표 보기에서 확인” 경고 |
| 행정규칙이 새로 발령됨 | 날짜·번호는 새 값으로, 요약에 “이전 판 기준, 다시 확인 필요” 표시 |
| 현행 목록에서 사라짐 | 상태를 ‘확인 필요’로 바꿈(폐지·제목 변경 가능) |
| 새 행정규칙 | 자동으로 목록에 추가(요약·쉬운 설명 없음, 분야는 제목 낱말로 자동 분류) |

쉬운 설명은 사람이 써야 하므로 자동으로 다시 쓰지 않습니다. 다시 볼 항목은 매번 `data/review_needed.json`에 모입니다.
`data/kid.json`에서 해당 설명을 고치고 `hash` 값을 지우거나 새로 맞추면 경고가 사라집니다(아래 ‘쉬운 설명 고치기’).

## 처음 설정 (한 번만)

### 1. 법제처 Open API 인증값(OC) 받기

1. [국가법령정보 공동활용](https://open.law.go.kr) → **사용자가입**에서 회원가입합니다(휴대전화 또는 아이핀 본인 인증).
2. 가입 화면의 **OPEN API 신청정보 → API인증키(OC)** 칸에 원하는 값을 직접 정해 적고 **중복확인**을 누릅니다.
   이 값이 OC이며, 나중에 **마이페이지 → API인증키관리**에서 다시 볼 수 있습니다.
3. **시스템정보**의 도메인주소(필수)에는 사이트 주소 `rormas0.github.io` 를 적습니다.
   서버장비의 IP주소는 GitHub Actions가 고정 IP를 쓰지 않아 정확한 값을 적을 수 없습니다(아래 참고).
4. **활용 목적**은 구체적으로 적습니다(예: “고용노동부 행정규칙과 산업안전보건법령을 검색하는 비영리 안내 사이트의 자동 갱신”).
   의미 없는 문구를 적으면 승인이 취소될 수 있다고 안내되어 있습니다.
5. 로그인 후 **OPEN API → OPEN API 신청**에서 **법령**과 **행정규칙** 목록·본문 API를 활용신청합니다.
6. **공동활용 신청리스트**에서 승인 결과를 확인합니다. 승인 전에는 호출해도 오류가 납니다.

문의: 사용신청 044-200-6797, 기술 문의 02-2109-6446 (국가법령정보 공동활용 이용안내 기준)

**서버 IP에 대해:** 첫 실행 후 Actions 기록에 `HTTP 403` 또는 인증 관련 경고가 나오면, 등록한 IP·도메인에서만 허용되는 상태일 수 있습니다.
이때는 아래 ‘내 컴퓨터에서 갱신하기’ 방법을 쓰거나(그 컴퓨터의 IP를 등록), 기술 문의 번호로 문의해 주세요.

### 2. 인증값을 GitHub 비밀 설정에 넣기

저장소 **Settings → Secrets and variables → Actions → New repository secret**

- Name: `LAW_OC`
- Secret: 받은 OC 값

인증값은 코드나 채팅에 적지 마세요. Secrets에 넣으면 공개 저장소여도 노출되지 않습니다.

### 3. GitHub Pages 켜기

저장소 **Settings → Pages → Build and deployment → Source** 를 **GitHub Actions** 로 바꿉니다.

### 4. 첫 실행

**Actions → 법제처 데이터 자동 갱신 및 사이트 배포 → Run workflow**
끝나면 `https://rormas0.github.io/Safety/` 에서 사이트가 열립니다.

## 내 컴퓨터에서 갱신하기 (선택)

파이썬 3.10 이상만 있으면 되고, 추가 설치는 필요 없습니다.

```bash
LAW_OC=내인증값 python scripts/update.py
python scripts/build.py
git add data public && git commit -m "수동 갱신" && git push
```

Windows PowerShell은 `$env:LAW_OC="내인증값"; python scripts/update.py` 처럼 씁니다.

## 쉬운 설명 고치기

`data/kid.json`에서 `"sa|36"`(산안법 제36조), `"ksr|22"`(안전보건규칙 제22조)처럼 `법|조문번호` 항목을 찾아 `kid` 문장을 고칩니다.
원문이 바뀐 뒤라면 `hash`를 현재 원문 기준으로 맞춰야 경고가 사라집니다.

```bash
python -c "import sys,json;sys.path.insert(0,'scripts');from common import thash;L=json.load(open('data/laws.json'));K=json.load(open('data/kid.json'));[K.__setitem__(f'{k}|{a[\"no\"]}',dict(K[f'{k}|{a[\"no\"]}'],hash=thash(a['text']))) for k,l in L.items() for a in l['articles']+l['annexes'] if f'{k}|{a[\"no\"]}' in K];json.dump(K,open('data/kid.json','w'),ensure_ascii=False,indent=1)"
```

(이 명령은 **모든** 설명의 기준을 현재 원문으로 맞춥니다. 설명을 다 확인한 뒤에만 실행하세요.)

## 폴더 구조

```
data/laws.json          법령 본문·별표 (자동 갱신)
data/kid.json           조문별 쉬운 설명 + 작성 기준 원문 해시 (사람이 관리)
data/guides.json        직접 정리한 지침·행정규칙 (날짜·번호는 자동 확인)
data/admrul_auto.json   API로 자동 수집한 고용노동부 행정규칙
data/state.json         마지막 실행 결과
data/review_needed.json 다시 볼 쉬운 설명·별표 목록
scripts/update.py       법제처 API 호출
scripts/build.py        사이트 만들기
site/template.html      화면 틀
public/index.html       배포되는 사이트 (자동 생성)
```

## 출처와 이용 조건

- 법령·행정규칙: 법제처 국가법령정보센터 / 국가법령정보 공동활용 Open API. 법령 본문은 저작권법 제7조에 따라 보호 대상이 아닙니다.
- 업무편람·지침 게시판 자료: 고용노동부 누리집. [저작권정책](https://www.moel.go.kr/site/copyright/copyrightList.do)에 따라 본문은 옮기지 않고 제목·담당부서·등록일·링크만 수동 등록했습니다. 이 자료는 API가 없어 자동 갱신되지 않습니다.
- 쉬운 설명·요약: 이 저장소에서 작성한 참고용 설명입니다.

# seo-audit-kit — 한국어 SEO·GEO 전체 점검 (Claude Code)

사이트 주소 1개를 넣으면 **한 번 수집 → 전문 에이전트 4명 병렬 점검 → SEO 점수(0~100)·우선순위 할 일·바로 붙일 수정 파일**을 만듭니다.
구글뿐 아니라 **네이버(Yeti·서치어드바이저·AI 브리핑)**와 **AI 검색(ChatGPT·Perplexity·구글 AI 개요) 인용 가능성**까지 봅니다. 조회만 하고 사이트는 바꾸지 않습니다.

## 설치 (둘 중 하나)

**A. 플러그인 (권장)** — Claude Code에서:
```
/plugin marketplace add hound-debug/seo-audit-kit
/plugin install seo-audit-kit@seo-audit-kit
```

**B. 수동 복사**
```bash
git clone https://github.com/hound-debug/seo-audit-kit.git && ./seo-audit-kit/install.sh
```
설치 후 Claude Code를 다시 시작합니다.

## 사용
```text
seo-full-audit 스킬로 https://example.com 전체 점검해줘
```
10~15분 뒤 작업 폴더에 이렇게 남습니다:

| 파일 | 내용 |
|---|---|
| `REPORT.md` | 결론 1줄 · 영역별 점수 · 치명/높음 발견 5개 |
| `ACTION-PLAN.md` | 우선순위 할 일 표 (고칠 곳·난이도·확인 방법) |
| `fixes/` | 제목·설명 수정안 CSV, JSON-LD 초안, robots·llms.txt 추가 줄 |
| `findings/` | 에이전트별 상세 근거 |
| `raw/` | 수집 원본 (30일 뒤 재측정 비교용) |

## 구성
| 이름 | 종류 | 맡는 것 | 가중치 |
|---|---|---|---|
| `seo-full-audit` | 스킬 | 수집·지휘·점수 합산·보고서 | — |
| `seo-technical-auditor` | 에이전트 | robots·사이트맵·canonical·noindex·상태 코드·속도·렌더링 | 30% |
| `seo-content-auditor` | 에이전트 | 제목·설명·H1·본문 두께·E-E-A-T·구조화 데이터 | 30% |
| `seo-geo-auditor` | 에이전트 | AI 봇 허용·llms.txt·인용 가능성·AI 검색 실측·외부 브랜드 정보 | 20% |
| `seo-keyword-gap-auditor` | 에이전트 | 키워드 기회 표·경쟁 공백·만들 페이지 제목 | 20% |

수집 스크립트 `skills/seo-full-audit/scripts/collect.py`는 파이썬 표준 라이브러리만 씁니다(설치 필요 없음). 단독 실행도 됩니다:
```bash
python3 skills/seo-full-audit/scripts/collect.py https://example.com ./out --max-pages 60
```

## 원칙
- 근거(URL·실제 값) 없는 발견은 보고서에 넣지 않습니다.
- 가격·평점·이용자 수는 확인된 출처가 없으면 `확인 필요`로 둡니다(지어내지 않음).
- 측정 도구 값이 없으면 검색량은 빈칸입니다.
- 숨은 글자·클로킹·AI용 지시문 같은 꼼수는 제안하지 않습니다.

## 출처
구조는 [AgriciDaniel/claude-seo](https://github.com/AgriciDaniel/claude-seo)(MIT)를 참고해 한국 검색 환경(네이버)에 맞게 줄였습니다.

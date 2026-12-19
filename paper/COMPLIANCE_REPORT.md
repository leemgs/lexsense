# LRE (Language Resources and Evaluation, Springer) 투고 규정 준수 점검

작성: 2026-12-19. 근거 문서(공식):
https://link.springer.com/journal/10579 ,
https://link.springer.com/journal/10579/submission-guidelines ,
https://link.springer.com/journal/10579/how-to-publish-with-us

## 1. 항목별 점검

| # | 규정(공식) | 현재 원고 | 판정 | 근거/명령 |
|---|---|---|---|---|
| 1 | 초록 150–250 단어 | 영문 초록 **233단어** | 충족 | `010_abstract.tex` |
| 2 | 키워드 4–6개 | **6개** | 충족 | `011_keywords.tex` |
| 3 | 인용 (저자, 연도), 목록 알파벳순 | `sn-basic` 저자-연도, 알파벳순, 52편 전수 본문 인용 | 충족 | `lre/manuscript.pdf` §References |
| 4 | DOI는 full link | 52편 중 DOI 보유 33편은 `https://doi.org/...`로 출력 | 충족 | `lre/reference-data.bib` |
| 5 | 단일맹검 → 저자명을 원고에 기재 | `manuscript.tex` 1쪽에 저자·소속·교신 이메일·ORCID | 충족 | `lre/manuscript.pdf` 1쪽 |
| 6 | 제출본은 **하나의 .tex** (input 금지) | `tools/make_lre_manuscript.py`가 절 파일을 합쳐 단일 `manuscript.tex` 생성 | 충족 | `lre/manuscript.tex` |
| 7 | Springer Nature 공식 LaTeX 템플릿 | `sn-jnl.cls`(v3.1, 2024-12) + `sn-basic.bst` | 충족 | `lre/` |
| 8 | `.bbl` 동봉 | `lre/manuscript.bbl` (52 entries) | 충족 | BibTeX 산출물 |
| 9 | 편집 가능한 원본 파일 동봉 | `.tex`, `.bbl`, `.bib`, `.cls`, `.bst`, 그림 4점 | 충족 | `lre/` |
| 10 | 그림: 벡터 선호(EPS), 차트 ≥300 dpi, 캡션은 본문에 | 아키텍처 **벡터 PDF**(19 KB), 차트 3점 **300 dpi PNG**, 캡션은 .tex 내 | 충족(벡터는 PDF; Springer는 PDF를 통상 수용) | `lre/fig-*.pdf/png` |
| 11 | 표: 편집 가능 텍스트, 캡션, 본문 순차 인용 | `booktabs` 규칙선만 사용, Table 1–13 모두 캡션·본문 인용 | 충족 | `lre/manuscript.pdf` |
| 12 | Statements and Declarations(Competing Interests, Funding, Ethics, Consent, Data availability) | `\section*{Statements and Declarations}`에 6개 항목 | 충족 | `lre/manuscript.tex` backmatter |
| 13 | 저자 기여(CRediT) | `Author contributions` 항목에 CRediT 역할 표기 | 충족 | 같은 곳 |
| 14 | AI 사용 문서화 | `Use of generative AI and AI-assisted technologies` 항목 | 충족 | 같은 곳 |
| 15 | 연구데이터·리소스 공개 권고 | 재생성 명령 2개, 실험 스크립트, 결과 JSON/MD, 저장소 URL | 충족(게재 시 공개 약속) | `Data availability` |
| 16 | 커버레터에 저자별 ORCID/홈페이지/CV | 커버레터에 ORCID 링크 + `leemgs.github.io` | 충족 | `lre/cover_letter.pdf` |
| 17 | 게재비 | 구독 경로 **0원**(OA 미선택), 페이지 요금 규정 없음 | 충족 | `JOURNAL_SELECTION.md` §1 |
| 18 | Overfull / 여백 | **Overfull 0**, PDF 전 페이지 여백 초과 0 | 충족 | `tools/check_pdf.py lre/manuscript.pdf` |
| 19 | 미정의 인용·참조 | **0** | 충족 | `manuscript.log` |
| 20 | 재현성 | `pytest` **29/29 통과**, `python experiments/run_all.py`로 E1–E10 전 수치 재생성 | 충족 | `code/tests`, `REPRODUCIBILITY.md` |
| 21 | 분량 | **38쪽**(단일 컬럼 12pt) — LRE는 "typically 18–25쪽"으로 권고하되 강제 상한 없음 | 참고(편집부 요청 시 부록 분리·축약 가능) | `lre/manuscript.pdf` |

## 2. 검증 명령 (재현용)

```bash
cd paper
python tools/make_references.py            # APA 7th 목록(095_references.tex) 재생성
python tools/make_lre_manuscript.py        # lre/manuscript.tex 단일 파일 생성
cd lre
tectonic -X compile manuscript.tex         # 또는 pdflatex → bibtex → pdflatex ×2
python ../tools/check_pdf.py manuscript.pdf
cd ../../code && python -m pytest -q       # 29 passed
```

## 3. 포털 제출 단계에서 남은 일 (메인 비서·사용자 확인 후)

1. Springer Nature Snapp(`submission.springernature.com`)에서 LRE 선택 → 계정/ORCID 연결.
2. 업로드: `manuscript.tex` + `manuscript.pdf` + `manuscript.bbl` + `reference-data.bib` + `sn-jnl.cls`/`sn-basic.bst` + 그림 4점 + `cover_letter.pdf`.
3. **Publication model**: 구독(Subscription) 선택 — Open Choice(OA) 선택 시 APC £2,590/$3,590/EUR2,890 발생.
4. Article type: **Full Length Paper**.
5. Statements 항목은 포털 입력란에도 동일 내용으로 기재(포털 입력이 최종 게재본에 사용됨).

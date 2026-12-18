# 투고 규정 준수 점검 (Information Processing & Management, Elsevier)

작성: 2026-12-18. 근거 문서(공식):
https://www.sciencedirect.com/journal/information-processing-and-management/publish/guide-for-authors ,
https://www.sciencedirect.com/journal/information-processing-and-management ,
https://mjl.clarivate.com/search-results?issn=0306-4573

## 1. 항목별 점검

| # | 규정(공식) | 현재 원고 | 판정 | 근거/명령 |
|---|---|---|---|---|
| 1 | 초록 250 단어 이내 | 영문 초록 **146단어** | 충족 | `010_abstract.tex` |
| 2 | 초록은 독립 서술, 불필요한 인용·비표준 약어 금지 | 인용 없음, PSI는 본문에서 정의 | 충족 | `010_abstract.tex` |
| 3 | 키워드 1–7개(영문), 여러 단어 조합('and'/'of') 회피 | **5개**, 조합 표현 없음 | 충족 | `011_keywords.tex` |
| 3a | **Highlights 필수**: 3–5개 불릿, 각 85자 이내 | **5개**(85/83/77/69/73자) | 충족 | `highlights.tex`·`highlights.pdf` |
| 4 | Title page 별도 파일(무기명 심사): 저자·소속(우편주소 포함)·교신저자 이메일·감사의 글·이해상충·CRediT | `title_page.tex`/`title_page.pdf`에 모두 기재 | 충족 | `title_page.pdf` (2쪽) |
| 5 | 익명 원고: 저자·소속·감사의 글·식별 가능 정보 제거 | `main.tex`에 저자 정보 없음, CRediT는 이름 없이 서술, 저장소 URL은 title page로 이동 | 충족 | `main.pdf` 1쪽 |
| 6 | 참고문헌 APA 7th, 알파벳순, DOI full link | `tools/make_references.py`가 `reference-data.bib`(33편)에서 APA 7th 목록 생성, 33/33 Crossref·arXiv·출판사 대조 | 충족 | `095_references.tex`, `REFERENCE_VERIFICATION.md`(문제 0) |
| 7 | 본문 인용 ↔ 목록 상호 일치 | 33편 전부 본문 인용, 미정의 인용 0 | 충족 | 인용 대조 스크립트, 빌드 로그 `undefined` 0 |
| 8 | 원고 형식: `.tex` + PDF("A PDF is not an acceptable source file"), Elsevier 공식 LaTeX 템플릿 | **`elsarticle`**(preprint, 12pt, authoryear) + `main.pdf`, LaTeX 소스 zip 동봉 | 충족 | `main.tex`, 제출 시 `IPM_manuscript_source.zip`(Supplementary material) |
| 9 | 표: 편집 가능 텍스트, 세로 규칙·음영 없음, 캡션·본문 인용 | `booktabs` 규칙선만 사용, Table 1–13 모두 캡션·본문 인용 | 충족 | `main.pdf` |
| 10 | 그림: 선화 벡터(EPS/PDF), 사진·차트 300 dpi, 캡션에 제목+설명 | 아키텍처 **벡터 PDF**, 차트 3종 **300 dpi PNG** | 충족 | `fig-system_architecture.pdf`, `fig-*.png` |
| 11 | Research data **Option C**: 저장소 예치·링크, 불가 시 사유 | 공개 저장소(GitHub) + 재생성 명령 2개, 익명 원고에는 사유와 함께 URL 보류 → title page에 URL | 충족 | `main.tex`(Data availability), `title_page.tex` |
| 12 | CRediT 저자 기여 | 저자 1인, 14개 역할 중 해당 역할 명시 | 충족 | `main.tex`, `title_page.tex` |
| 13 | Declaration of competing interest / Funding | "no known competing…"(단독 저자) / "This research did not receive any specific grant…" | 충족 | `main.tex` |
| 14 | **생성형 AI 사용 고지**(참고문헌 앞 별도 절) | "Declaration of generative AI and AI-assisted technologies…" 절을 참고문헌 직전에 배치 | 충족 | `main.tex` |
| 15 | 페이지 상한·페이지 차지 | 규정 없음. 현재 **28쪽**(단일 컬럼 12pt 제출본) | 충족 | `main.log` |
| 16 | 게재비 | 구독(Subscription, Non-OA) 경로 **0원**, OA 선택 시에만 APC USD 3,350 | 충족(포털에서 OA 미선택) | `JOURNAL_SELECTION.md` |
| 17 | 폭 초과·Overfull | **Overfull \hbox 0건**, PDF 전 페이지 여백 초과 0건 | 충족 | `tools/check_pdf.py`, `build.log` |
| 18 | 미정의 인용·참조 | **0건** | 충족 | `grep -c undefined build.log` |
| 19 | 연구윤리(인간 피험자·개인정보) | 합성 코퍼스, 실개인정보 없음 | 충족 | §5·Declarations |
| 20 | 코드·데이터 재현성 | `pytest` **24/24 통과**, `python experiments/run_all.py`로 모든 수치 재생성 | 충족 | `code/tests`, `REPRODUCIBILITY.md` |

## 2. 검증 명령 (재현용)

```bash
cd paper
python tools/make_references.py                # APA 7th 목록 재생성(095_references.tex)
pdflatex -interaction=nonstopmode main.tex \
  && pdflatex -interaction=nonstopmode main.tex > build.log
pdflatex -interaction=nonstopmode title_page.tex
grep -c "Overfull" build.log                   # 0
grep -c "undefined" build.log                  # 0
grep "Output written" build.log                # 28 pages
python tools/check_pdf.py main.pdf             # OK (여백 초과 0)
python tools/verify_refs.py                    # 33 entries, 문제 0
cd ../code && python -m pytest -q              # 24 passed
```

## 3. 남은 제출 전 할 일(포털 단계)

1. Editorial Manager에서 **Subscription(Non-OA)** 경로 선택 → APC 0원. OA 옵션이 기본 선택되어 있으면 반드시 해제.
2. 업로드 파일: 익명 원고(`main.pdf`) · Title page(`title_page.pdf`) · **Highlights(`highlights.pdf`)** · Cover letter(`cover_letter.pdf`) · LaTeX 소스 zip(Supplementary material).
3. ORCID `0000-0003-1845-7132` 연결, 전화번호는 포털 입력(원고에는 미기재).
4. **ISFI 중복투고 문제**: `ISFI-D-25-01464`가 심사 중이면 Elsevier 제출 선언("not under consideration elsewhere")과 충돌하므로, 제출 전 사용자 결정(철회 또는 보류)이 필요하다. `handoffs/📄-lexsense-대체-0-scie-저널-선정-투고/` 참조.

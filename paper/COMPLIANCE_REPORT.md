# 투고 규정 준수 점검 (Information Systems Frontiers)

작성: 2026-12-18. 근거 문서: https://link.springer.com/journal/10796/submission-guidelines ,
https://link.springer.com/journal/10796/how-to-publish-with-us , https://link.springer.com/journal/10796

## 1. 항목별 점검

| # | 규정(공식) | 현재 원고 | 판정 | 근거/명령 |
|---|---|---|---|---|
| 1 | 초록 100–150 단어 | 영문 초록 **141단어** | 충족 | `010_abstract.tex` |
| 2 | 초록에 정의되지 않은 약어·불명 참조 금지 | 약어 없음(PSI는 본문에서 정의), 인용 없음 | 충족 | `010_abstract.tex` |
| 3 | 키워드 4–6개 | **5개** | 충족 | `010_abstract.tex` |
| 4 | Title page: 저자명·소속·이메일 | Geunsik Lim, Sungkyunkwan University, leemgs@g.skku.edu | 충족(전화·팩스는 제출 포털 입력 항목) | `005_author.tex` |
| 5 | 참고문헌: 저자–연도 인용, 목록 알파벳순, DOI full link | `sn-jnl` `sn-basic`(natbib authoryear) + `sn-basic.bst`, **33편** 모두 DOI 또는 정식 URL | 충족 | `REFERENCE_VERIFICATION.md` (33/33 verified, 문제 0) |
| 6 | 본문에서 인용한 문헌만 목록에 포함 | 33편 전부 본문 인용됨(bibtex 경고 0) | 충족 | `paper/main.blg` 경고 0 |
| 7 | 표·그림 번호·캡션·본문 인용 순서 | Table 1–13, Fig. 1–4, 모두 본문에서 순차 인용 | 충족 | `paper/main.pdf` |
| 8 | 그림: 선화 벡터 권장, halftone 300 dpi 이상 | 아키텍처 **벡터 PDF**, 차트 3종 **300 dpi PNG** | 충족 | `fig-system_architecture.pdf`, `fig-*.png` |
| 9 | 그림 파일명 규칙(Fig + 번호) | `fig-…` 명명, 문서 내 numbering 자동 | 충족(권장 사항) | — |
| 10 | LaTeX 제출 시 하위 폴더 사용 금지 | 그림·bib·bst 모두 `paper/` 루트 | 충족 | `ls paper/` |
| 11 | Declarations: Ethics approval / Consent / Data availability / Competing interests / Funding / Author contributions | 6개 모두 기재 + 생성형 AI 사용 고지 추가 | 충족 | `main.tex` backmatter |
| 12 | Data availability에 데이터·코드 위치 명시 | GitHub 저장소 URL + 재생성 명령 2개 | 충족 | `main.tex` |
| 13 | 페이지 상한·페이지 차지 | 규정 없음. 현재 **22쪽**, 초과 페이지 요금 없음 | 충족 | `paper/main.log` |
| 14 | 게재비 | 구독(Traditional) 경로 선택 시 **0원** | 충족(투고 시 OA 미선택) | `JOURNAL_SELECTION.md` |
| 15 | 원고 형식 | Springer Nature `sn-jnl` 클래스, `pdflatex` 빌드 | 충족 | `paper/build.log` |
| 16 | 폭 초과·Overfull | **Overfull \hbox 0건**, PDF 전 페이지 여백 초과 0건 | 충족 | `tools/check_pdf.py`, `build.log` |
| 17 | 미정의 인용·참조 | **0건** | 충족 | `grep -c undefined paper/build.log` |
| 18 | 익명 심사 | ISFI는 비익명 제출(저자 정보 포함). `\anonymous=false` | 충족 | `main.tex` |
| 19 | 연구윤리 | 인간 피험자·개인정보 없음, 합성 코퍼스 | 충족 | Declarations |

## 2. 검증 명령 (재현용)

```bash
cd paper
pdflatex -interaction=nonstopmode main.tex && bibtex main \
  && pdflatex -interaction=nonstopmode main.tex \
  && pdflatex -interaction=nonstopmode main.tex > build.log
grep -c "Overfull \\\\hbox" build.log          # 0
grep -c "undefined" build.log                  # 0
grep "Output written" build.log                # 22 pages
python tools/check_pdf.py main.pdf             # OK (여백 초과 0)
python tools/verify_refs.py                    # 33 entries, 문제 0
```

## 3. 남은 제출 전 할 일(포털 단계)

1. ORCID 연결, 전화번호는 포털 입력(원고에는 미기재 — 개인정보 노출 최소화).
2. Open Access **선택하지 않음**(구독 모델) → APC 0원.
3. Cover letter에 (i) 구독 모델 선택, (ii) 코드·데이터 공개 위치, (iii) 특집호("AI Adoption, Governance and Innovation for Responsible Futures") 지원 의사 중 하나를 명시.
4. `paper/main.pdf`와 소스 일괄(zip) 업로드.

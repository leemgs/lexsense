# 재현 안내 (Reproducibility)

이 저장소의 모든 수치는 **한 명령**으로 재생성된다. 이 문서는 무엇이 어떤 파일에서 나오는지, 어떤 환경에서 측정했는지, 그리고 무엇이 재현되지 않는지(합성 데이터의 한계)를 밝힌다.

## 1. 한 명령 재현

```bash
cd code
bash scripts/reproduce.sh
```

이 스크립트가 하는 일:
1. GovSense-1k v2 코퍼스를 easy/medium/hard 세 난이도로 재생성
2. `experiments/run_all.py` 실행 → E1–E10 측정 → `paper/results/results.json`, `paper/results/RESULTS.md`, 그림 3종 갱신
3. `pytest tests -q` (29개 테스트)
4. `paper/`에서 `tools/make_references.py`(APA 7th 목록 재생성) → `pdflatex ×2` → `title_page.tex` 빌드
5. 검사: Overfull 0, 페이지 수, PDF 여백 초과 0(`tools/check_pdf.py`), 참고문헌 전수 검증(`tools/verify_refs.py`)

## 2. 환경

| 항목 | 값 |
|---|---|
| Python | 3.12.16 |
| scikit-learn / numpy | 1.10.0 / 2.5.4 |
| matplotlib | 3.11.2 |
| TeX | pdfTeX 3.141592653 (TeX Live 2026) — elsarticle 빌드(`main.tex`), Tectonic 0.15 — LRE 빌드(`lre/manuscript.tex`, `sn-jnl`) |
| 실행 환경 | Linux 6.12, 단일 CPU 프로세스 |

의존성은 `code/requirements.txt`에 고정되어 있다(`pandas, numpy, scikit-learn, python-dateutil, tqdm`, 테스트는 `pytest`).

## 3. 데이터와 무결성

| 데이터 | 문서 수 | SHA-256 앞 16자리 |
|---|---|---|
| `code/data/govsense_v2/easy/govsense_v2.jsonl` | 1,320 | `d9eb0990a3e0bb10` |
| `code/data/govsense_v2/medium/govsense_v2.jsonl` | 1,320 | `9279e4cfb80ab35b` |
| `code/data/govsense_v2/hard/govsense_v2.jsonl` | 1,320 | `0cc37a3ae245f12f` |

- 1,320 = 핵심 1,200(범주 400/300/250/250, 3개월) + 저자원 스트레스 120(스페인어·아랍어·베트남어 각 40).
- 생성기: `code/src/lexsense/ingest/generator_govsense2.py`, 시드 기본값 `20241218`, 설정은 각 디렉터리의 `meta.json`에 기록.
- 분할: 범주 층화 70/15/15, 스트레스 문서는 평가 분할에만 포함(훈련 840 / 개발 179 / 평가 301).
- 같은 시드 → 바이트 단위 동일 파일(`tests/test_generator_v2.py::test_generator_is_deterministic`).

## 4. 실험–본문 대응표

| 실험 | 측정 내용 | 본문 위치 | 결과 원자료 |
|---|---|---|---|
| E1 | 난이도 사다리(0.95/0.75/0.55), 언어별·범주별 성능 | §4.4, Table 5–7, Fig. 2 | `results.json:e1` |
| E2 | 특징·분류기 소거(uni/bi/char n-gram, LR/SVM/NB) | §4.4, Table 9 | `e2` |
| E3 | 드리프트 성능 하락, 라벨 없는 모니터 3종, 재학습 회복 | §5.1, Table 10, Fig. 3–4 | `e3` |
| E4 | 학습·추론 시간(3회 중앙값) | §4.4 말미 | `e4` |
| E5 | 근거 연결 보고·감사 경로, 주입 오류 3종 탐지 | §5.2, Table 11 | `e5` |
| E6 | 부트스트랩 신뢰구간, 명시/비명시 분해, 혼동 상위 쌍 | §4.4, Table 8 | `e6` |
| E7 | 시드 5개 반복(평균±표준편차) | §4.4, Table 5 | `e7` |
| E8 | 드리프트 강도(0.3/0.7/1.0) 및 PSI 구간(5/10/20) 민감도 | §5.1, Table 12 | `e8` |
| E9 | 명제 검증: 살리언스 분해·상한, 재명명 분해(σ_eff, κ), PSI 세분화 단조성·null 보정, 레이블 분포 축약 | §3, Table 4–7 | `e9` |
| E10 | 순열 검정(500회) 보정 모니터: 입력/신뢰도/예측 레이블 분포 + 구간별 고정 임계값 대조 | §5.2, Table 8 | `e10` |

## 5. 재현되지 않는 것 (명시)

- **실데이터 성능**: 코퍼스는 합성이며, 수치는 진단값이다. 실데이터 일반화 성능을 주장하지 않는다.
- **LLM/다국어 인코더 경로, 크롤러, 대시보드**: 공개 범위 밖(내부 배포). 성능 주장 없음.
- **사용자 연구, 실데이터 주석 일치도(κ)**: 수행하지 않았다. `paper/REVIEWER_ACCEPT_TODO.md` P0–P1 참조.

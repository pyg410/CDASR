# CDASR v3 검토 기록

## 범위와 판정

v3는 기존 v2를 보존한 별도 실험 경로다. 전체 요청의 완료 판정은 **PARTIAL**이다. 구현된 검색·문맥·계약·예산 경로는 실행했지만, 독립 데이터셋, 실제 모델 전체 비교, SQL 생성 정확도 및 OpenSearch 서비스 통합 검증은 미완료다. 자세한 상태는 [추적표](v3_requirements_traceability.md)를 따른다.

## 변경 전 재현

기존 테스트 44개 통과를 `reports/v3/baseline_tests.txt`에 기록했다. 원본 코드는 `v2_source_snapshot.tar.gz`, 파일 해시는 `baseline_fingerprint.json`에 보존했다. v2 strict 426개 질문 × 7개 설정을 재실행했고 Recall·후보 수·해석 보존율 차이는 0이다(`v2_reproduction_deltas.csv`).

`bug_reproduction.json`과 `regression_before.txt`에는 문맥 전환 중 metric/dimension/status 소실, MMR 뒤 점수순 재정렬, 잘못된 FK 타입 승인 등을 기록했다. 수정 후에는 구조화 상태, MMR 순서 유지 옵션, 복합 키·타입·카디널리티 검증으로 회귀를 막는다. 기존 coverage cutoff의 독립 알고리즘은 여전히 미구현이다.

## 주요 결과와 반증

10k 카탈로그의 이체 테이블 3,991개에서 전역 Top-100은 전자금융에 집중됐다. 메타데이터 해석 25개 중 전역 검색은 1개, 그룹 예약은 25개를 초기 후보에 남겼다. 이는 초기 후보 복구 실험이며 최종 SQL 정확도가 아니다.

49개 홀드아웃은 7개 작업 그룹에 불과하다. 결과와 신뢰구간은 [자동 생성 보고서](../reports/v3/final_report.md)를 참조한다. Dynamic lambda 및 여러 선택 순서의 동일 결과는 개선 근거가 없다는 뜻이다. 높은 v3 Recall만으로 시스템 복잡성을 정당화하지 않는다.

## 재현 원칙

각 실행의 `manifest.json`은 코드 해시·설정·표본 수를 저장한다. 오래된 실험은 그 manifest의 구현에 대한 결과다. 코드 수정 후 기존 수치를 최신 코드의 결과로 소급하지 않는다. 실행하지 않은 실험의 결과 CSV는 생성하지 않는다.

## 추가 공정성 점검

`reports/v3/contract_baseline/`는 최초 holdout 실행 이후 추가한 진단이다. 동일 구조화 문맥과 semantic contract를 유지하고 그룹 검색/routing/가상 스키마/MMR/fallback을 비활성화한 simple_contract@2가 full_v3와 동일한 Recall 1.0, 후보 1.142857, 충분성 1.0을 보였다. 따라서 이 holdout에서 복잡한 검색 구성의 추가 효과는 입증되지 않았다. 사전 등록 비교로 취급하지 않으며 matched-recall sweep은 여전히 부족하다.

## 추가 회귀 검증

최종 구현 테스트는 72개 통과했다(`reports/v3/tests.log`). 예산 초과 집합의 응답 잔존, clarification debug 일관성, 제한 테이블의 동등 해석 scope 노출, 복합 FK 전체 키 및 거절한 data type 선택을 추가로 검증했다. v2 보존 대상 25개 파일은 해시가 일치하며 tracked v1/v2 결과에도 변경이 없다.

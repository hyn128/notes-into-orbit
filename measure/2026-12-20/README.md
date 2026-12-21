# 자동 저장 실측 (2026-12-20)

결과는 저장소 맨 위 README의 "효과" 절에 있습니다. 이 실측에 쓴 틀은 스킬 이름을 바꾸기 전 판(`skills/elastic-memory/templates/`, 커밋 "Cover Codex and Gemini CLI in skill docs and README")입니다. `mkvault.py`는 그 판의 틀을 읽으므로, 다시 만들려면 그 커밋을 꺼내 실행합니다.

| 파일 | 내용 |
|---|---|
| `sessions/` | 시험 대화 세 개. 사진 경로는 실행할 때 쓴 임시 폴더 기준입니다 |
| `mkvault.py` | 시험용 볼트를 만드는 스크립트. 기준표 있음과 없음을 만듭니다 |
| `data.tar.gz` | 대화에 붙인 사진 15장(`inbox/`)과 12번 실행의 지시문, 결과 볼트(`runs/`) |
| `score.py` | 채점 스크립트 |
| `score.json` | 채점 결과 |

다시 채점하려면:

```bash
tar xzf data.tar.gz
python3 score.py
```

대화에 나오는 키와 비밀번호는 시험용으로 지어낸 값입니다.

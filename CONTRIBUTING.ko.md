<p align="right"><a href="CONTRIBUTING.md">English</a> | 한국어</p>

# 기여하기

버그 제보, 아이디어, 수정 모두 환영합니다.

## 버그 제보

GitHub 이슈에 아래 내용을 적어 주세요.

- 쓰는 도구와 버전 (Claude Code, Codex, Gemini CLI)
- 무엇이라고 말했는지, 무엇이 일어났는지, 무엇을 기대했는지
- 문제와 관련된 `vault.json` 설정
- 문서 폴더에서 `python3 .vault/check_vault.py .`를 실행한 결과

올리기 전에 키, 토큰, 비밀번호, 개인 경로, 공개하면 안 되는 문서 내용은 지워 주세요.

## 기능 제안

먼저 이슈를 열고 상황을 적어 주세요. 무엇을 하던 중이었는지, AI에게 무엇이라고 말했는지, 무엇이 보이길 원했는지 적으면 됩니다. 기능 이름보다 상황이 판단하기 쉽습니다.

## 파일 위치

| 위치 | 내용 |
|---|---|
| `skills/notes-into-orbit/SKILL.md` | AI가 스킬을 쓸 때 읽는 지침 |
| `skills/notes-into-orbit/references/` | 처음 설정, 저장, 기존 폴더 들여오기, 대화 옮기기의 자세한 순서 |
| `skills/notes-into-orbit/templates/` | 처음 설정 때 문서 폴더에 복사하는 파일 |
| `scripts/` | 스크립트. 처음 설정 때 문서 폴더의 `.vault/`에도 복사됩니다 |
| `hooks/` | Claude Code(`claude.json`), Codex(`codex.json`)의 훅 설정. Gemini CLI 훅은 `skills/notes-into-orbit/templates/gemini-settings.json`에 있고 처음 설정 때 볼트에 들어갑니다. 모두 `vault_hooks.py`를 부릅니다. `hooks/hooks.json`은 두지 않습니다. Claude가 이 파일을 읽고 모르는 이벤트가 있으면 거부합니다 |
| `assets/` | README 그림. SVG 파일은 옆에 있는 파이썬 파일이 만듭니다 |

## 고칠 때

- 스크립트는 파이썬 표준 라이브러리만 씁니다. 패키지를 추가하지 않습니다.
- `SKILL.md`는 짧게 유지합니다. AI가 스킬을 쓸 때마다 읽으므로 한 줄이 늘면 모든 세션에서 토큰이 늘어납니다.
- 훅을 고치면 세 도구에서 모두 되게 하고, 빠지는 도구가 있으면 풀 리퀘스트에 적어 주세요.
- `README.md`와 `README.ko.md`는 함께 고칩니다.
- SVG 파일은 직접 고치지 않습니다. `make_header.py`나 `make_svgs.py`를 고친 뒤 `assets/`에서 실행합니다.

```bash
python3 make_header.py header.svg
```

```bash
python3 make_svgs.py .
```

```bash
python3 make_svgs.py . en
```

플러그인 아이콘(`.claude-plugin/icon.png`)은 `make_icon.py`로 만듭니다.

```bash
python3 make_icon.py ../.claude-plugin/icon.png
```

## 확인하기

시험용 문서 폴더를 만들고 그 폴더에서 AI를 열어 `문서 폴더 설정해 줘`라고 말합니다. 그다음 그 폴더에서 아래를 실행합니다.

```bash
python3 .vault/check_vault.py .
```

```bash
python3 .vault/vault_sync.py . --dry-run
```

`check_vault.py`에 오류가 없어야 합니다. `SKILL.md`, references, 훅을 고쳤다면 세 도구 가운데 하나 이상에서 짧게 대화해 보고, 어떤 도구로 해 봤는지 풀 리퀘스트에 적어 주세요.

## 풀 리퀘스트

- 풀 리퀘스트 하나에 변경 하나만 담습니다.
- 왜 필요한지 한 줄로 적습니다.
- 기여한 코드는 이 프로젝트와 같은 MIT 라이선스로 배포됩니다.

# claude-skill-nano-banana

Claude Code 스킬 — Google **Nano Banana**(Gemini 이미지 모델, Google Cloud의 Gemini Enterprise Agent Platform — 옛 Vertex AI)로
이미지를 **생성·편집**합니다. 텍스트→이미지, 기존 이미지 편집(`--ref`), 다중 참조 합성에 더해,
기본 모델인 **Nano Banana 3**(2026년 12월 출시)으로 투명 배경, 선명하게 키우기(최대 8K),
일부만 고치기, 레이어 분리, 글자를 고칠 수 있는 SVG까지 만듭니다.

> 디자이너·비개발자용 안내입니다. **터미널 명령을 직접 칠 필요 없습니다** —
> Claude Code 채팅창에 한국어로 부탁하면 Claude 가 알아서 처리합니다.

---

## 이번 판에서 새로 된 것 (2026년 12월 11일)

기본 모델이 구글의 새 모델 **Nano Banana 3**으로 바뀌었습니다. 새로 되는 일은 다음과 같습니다.

- **투명 배경** — 배경이 비어 있는 PNG를 바로 만들고, 사진에서 대상만 오려 낼 수도 있습니다.
- **선명하게 키우기** — 그림 내용은 그대로 두고 2K·4K·8K로 키웁니다.
- **정확한 픽셀 크기와 8K** — "1200x630"처럼 크기를 그대로 말할 수 있고, 가장 크게는 8K까지 만듭니다.
- **일부만 고치기** — 표시한 영역만 바꿉니다. 나머지는 거의 그대로 유지됩니다.
- **레이어 분리** — 그림 한 장을 배경 한 장과 대상별 투명 PNG로 나눕니다.
- **글자를 고칠 수 있는 포스터(SVG)** — 글자가 그림이 아니라 진짜 글자로 들어가서, 나중에 디자인 도구에서 고칠 수 있습니다.

달라진 점도 있습니다.

- 글자가 들어간 그림도 기본 모델로 만듭니다. 예전처럼 Pro로 자동으로 바뀌지 않으며, 원하면 "프로로"라고 말하면 됩니다.
- 그림을 수정할 때 비율을 따로 말하지 않으면 원본 비율을 그대로 둡니다.
- **Python 3.11 이상**이 필요합니다(예전에는 3.10). 갱신한 뒤 처음 쓸 때 전용 환경을 한 번 다시 만드느라 1분쯤 걸립니다(자동).

받으려면 아래 [갱신](#갱신-스킬이-업데이트되면)을, 말하는 법은 [쓰는 법](#쓰는-법--채팅으로-부탁만) 표를 보세요.

---

## 설치 (한 번만)

이미 nano-banana 를 zip 등으로 받아 쓰던 분도, 아래로 git 버전으로 교체하면
앞으로 갱신이 훨씬 쉬워집니다.

### Claude Code 에게 이렇게 부탁하세요 (권장)

> "이 repo 에서 nano-banana 스킬을 `~/.claude/skills/nano-banana` 에 설치해줘.
> 기존 폴더가 있으면 지우고 새로 clone 해줘:
> `https://github.com/hwangx/claude-skill-nano-banana`"

Claude 가 기존 폴더 제거 → `git clone` 까지 해줍니다. 끝나면 **Claude Code 를 재시작**하세요.

### (참고) 수동 설치 명령

```bash
rm -rf ~/.claude/skills/nano-banana
git clone https://github.com/hwangx/claude-skill-nano-banana ~/.claude/skills/nano-banana
```

> 이 repo 가 public 이면 인증 없이 바로 clone 됩니다. (private 포크라면 처음 한 번
> GitHub 로그인이 필요 — `gh auth login` 또는 로그인 팝업을 따르세요. 이 인증만은
> 본인 계정이라 Claude 가 대신 못 합니다.)

---

## 갱신 (스킬이 업데이트되면)

> "nano-banana 스킬 최신으로 업데이트해줘"

Claude 가 `git pull` 해줍니다. (수동: `cd ~/.claude/skills/nano-banana && git pull`)

---

## 사전 준비 (이미 `gemini-consult` 써봤으면 끝)

이 스킬은 사용자 **본인 GCP 프로젝트**의 Agent Platform(옛 Vertex AI)으로 이미지를 만듭니다 (그쪽으로 과금):

- Python 3.11 이상 (`google-genai`는 따로 설치하지 않습니다 — 처음 쓸 때 `scripts/run.sh`가
  스킬 폴더 안에 전용 환경 `.venv` 를 스스로 만듭니다. 1분 안팎)
- `gcloud auth application-default login`
- 본인 GCP 프로젝트에 **Agent Platform API 활성화 + 결제 연결** — 옛 이름은 Vertex AI API이고,
  서비스 주소 `aiplatform.googleapis.com`은 그대로입니다. 이미 켜 두었다면 다시 할 일은 없습니다.

> 구글이 2026년에 Vertex AI를 **Gemini Enterprise Agent Platform**으로 이름을 바꾸고 문서를
> 옮겼습니다. 예전 Vertex AI 문서는 더 이상 갱신되지 않으니, 모델 정보는
> [`references/api-reference.md`](references/api-reference.md) 맨 위의 새 문서 링크를 보세요.

---

## 쓰는 법 — 채팅으로 부탁만

| 하고 싶은 것 | 이렇게 말하면 됨 |
|---|---|
| 이미지 생성 | "가을 아침 정원사 일러스트 만들어줘, 세로로" |
| 로고·OG 카드 (글자) | "신제품 출시 OG 카드 만들어줘, 1200x630으로" (픽셀 크기를 그대로 지정할 수 있습니다) |
| 기존 이미지 편집 | "이 이미지 배경만 네이비로 바꿔줘" (`--ref` 자동 사용, 원본 비율 유지) |
| 투명 배경 | "이 아이콘 배경 투명하게 만들어줘", "이 사진에서 의자만 누끼 따줘" |
| 선명하게 키우기 | "이 그림 4K로 키워줘" (그림 내용은 그대로, 2K·4K·8K) |
| 일부만 고치기 | "이 그림에서 표시한 부분만 바꿔줘" (흰색=고칠 곳인 마스크 PNG를 주거나, 영역을 말로 알려 주세요) |
| 레이어 분리 | "이 그림을 배경·컵·사람 레이어로 나눠줘" (배경 1장 + 투명 PNG 여러 장) |
| 글자를 고칠 수 있는 포스터 | "행사 포스터를 SVG로 만들어줘" (`.svg` 안의 글자는 그림이 아니라 진짜 글자라서 디자인 도구에서 고칠 수 있습니다. 미리보기 PNG 포함) |
| 시리즈 톤 통일 | 작업 폴더에 `DESIGN.md` 두고 "이 톤으로 만들어줘" |

> 비용 참고(구글 정가, 2026-12-11 확인): 1K 한 장 약 $0.034, 2K $0.05, 4K $0.113, 8K $0.34에
> 생각 토큰 값이 조금 더 붙습니다. 레이어 분리와 SVG는 **레이어마다 한 장 값**이 들고 몇 분 걸릴 수 있습니다.

자세한 사용법·프롬프트 요령은 디자이너용 가이드 문서를 참고하세요.

---

## 구성

```
nano-banana/
├── SKILL.md                     스킬 본체 (Claude 가 읽는 지침)
├── requirements.txt             전용 환경에 설치할 패키지 (google-genai)
├── scripts/run.sh               전용 환경(.venv)을 만들고 그 파이썬으로 실행
├── scripts/generate.py          Agent Platform(옛 Vertex AI) 호출 (google-genai SDK, stdlib only)
├── scripts/make_mask.py         "일부만 고치기"용 마스크 PNG 만들기 (stdlib only)
├── tests/                       스크립트 자동 시험 (구글 호출 없음, 비용 없음)
└── references/
    ├── prompting-guide.md       5슬롯 프롬프트·텍스트 렌더링·카메라 제어·편집 패턴·새 기능 프롬프트
    └── api-reference.md          모델·옵션·비용·에러 레퍼런스
```

네 모델: `nano-banana-3`(기본, Nano Banana 3), `nano-banana-2`(이전 기본, Nano Banana 2.1),
`nano-banana-pro`(Gemini 3 Pro Image), `nano-banana`(legacy — 구글이 2027년 3월 15일에 종료).
글자가 들어간 그림도 기본 모델로 만들며, "프로로"처럼 직접 지정할 수 있습니다.
투명 배경·키우기·일부만 고치기·레이어 분리·SVG·8K는 Nano Banana 3에서만 됩니다.

---

*This project is independent and not affiliated with, endorsed by, or sponsored
by Anthropic or Google. "Claude", "Claude Code", "Gemini", and "Nano Banana" are
trademarks of their respective owners. Licensed under MIT — see [LICENSE](LICENSE).*

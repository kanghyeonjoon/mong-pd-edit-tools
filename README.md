# mong-pd-edit-tools

Mong PD의 인터뷰형 유튜브 영상 편집 자동화 도구입니다. Premiere Pro를 스크립트로 움직여 컷 편집, 자막, 쉼 정리, 검수를 합니다.

## 들어 있는 것

| 폴더 | 내용 |
|---|---|
| [`premiere-toolkit/`](premiere-toolkit/) | 촬영 원본에서 Premiere 시퀀스까지 만드는 도구: 받아쓰기(faster-whisper), 편집 구성표 → 편집 계획 → ffmpeg 미리보기, 자막·자막 바·설명판·사진·효과음·배경음 배치, 쉼 정리, 자막 시간 맞추기, 화면·소리 점검, 내보내기 |
| [`edit-engine/`](edit-engine/) | 이미 편집된 Premiere 시퀀스를 읽어 규칙으로 검사하고, 바꿀 것만 계획·적용·검증하는 규칙 엔진 (Python, 테스트 포함) |
| [`skills/`](skills/) | AI 편집 보조(Claude Code·Codex)에게 편집 규칙과 작업 순서를 알려 주는 스킬 문서 |

## 작업 흐름

1. 카메라 동기화(`sync.py`), 카메라 화면 훑기(`frame_survey.py`: 머리 위치·벽 밝기), 받아쓰기(`asr.py`, `words.py`)
2. 편집 구성표(`spec.py`) → 편집 계획(`build_plan.py`) → ffmpeg 미리보기(`render_preview.py`)
3. 설명 사진 다듬기(`fix_photos.py`, `soften_text.py`): AI로 만든 사진의 가짜 글씨 흐리기, 두 장이 이어 붙은 사진 잘라 내기, 자막처럼 박힌 글자 지우기
4. Premiere 빌드(`premiere_build.py` → `premiere/step01~09*.jsx`, `lumetri.jsx`)와 색 맞추기(`calibrate_lumetri.py`)
5. 사람이 Premiere에서 직접 다듬는 동안 읽기 전용 점검(`caption_sync.py`, `layer_audit.py`, `face_sync.py`, `dup_audit.py`, `listen_live.py`)으로 문제를 찾고, 필요한 곳만 고치기
6. 내보내기(`export_ame.py`)

## 공개본 안내

- 실제 의뢰 영상의 촬영 원본, Premiere 프로젝트, 대본, 자막, 화면 캡처, 음원은 넣지 않았습니다.
- 의뢰처 정보, 출연자 이름, 영상 주제는 넣지 않았습니다. 출연자는 출연자A·출연자B·출연자C로 적었습니다.
- 편마다 새로 쓰는 구성표 `spec.py`는 형식만 보여 주는 예시입니다. 카메라 설정 `cams.py`의 맨 위 설명, 받아쓰기 힌트(`asr.py`·`listen_live.py`의 `PROMPT`), 받아쓰기 고침표(`draft_turns.py`의 `FIX`)도 예시로 바꿨습니다.
- 코드 속 경로(`/Volumes/Untitled/client/…`, `/Users/me/…`)는 원래 작업 환경 기준입니다. 쓰실 때는 자기 환경에 맞게 바꿔야 합니다.

## 필요한 것

- macOS, Adobe Premiere Pro 2026, Premiere에 연결되는 CEP 브리지 패널(localhost:9801 웹소켓, 토큰 파일 `~/.premierpro-mcp/cep-token`)
- Python 3.9 이상: `faster-whisper`, `numpy`, `opencv-python`, `onnxruntime`, `Pillow`
- ffmpeg, Node.js(브리지 패널의 `ws` 모듈, 위치는 환경 변수 `PREMIERE_BRIDGE`)

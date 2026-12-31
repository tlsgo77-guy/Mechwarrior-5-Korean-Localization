# MW5-KR — MechWarrior 5: Mercenaries 한국어 런처

MechWarrior 5: Mercenaries(Steam)를 한국어로 실행하는 모드와 언어 선택 런처입니다.
BattleTech-KR과 같은 방식으로, 런처에서 언어를 고르고 [게임 시작]을 누르면 됩니다.

번역은 커뮤니티 한글패치
([angel606k/Mechwarrior-5-Korean-Localization](https://github.com/angel606k/Mechwarrior-5-Korean-Localization),
릴리스 `V1.1_20261023`)를 바탕으로 하고, 그 번역표 전체를 Claude Sonnet 5.6으로 검증해 고친 것입니다.

- 확인한 게임 판: 1.16.405 (Steam)
- 이 판: [VERSION](VERSION)

## 빠른 시작

```powershell
powershell -ExecutionPolicy Bypass -File .\install.ps1     # 빌드 + 설치
```

바탕 화면의 **MechWarrior 5 한국어 런처**를 열어 언어를 고르고 [게임 시작].
제거는 `uninstall.ps1`. 자세한 내용은 [docs/사용법.md](docs/사용법.md).

필요한 것: Windows, Python 3 (번역표·pak 빌드), .NET Framework 4 (런처 컴파일; Windows에 들어 있음).

## 무엇이 들어 있나

| 경로 | 내용 |
|---|---|
| `launcher/` | 언어 선택 런처(C# WinForms). 한국어면 모드를 켜고, 다른 언어면 끄고, 게임 언어 설정을 맞춘 뒤 Steam으로 게임을 시작 |
| `install.ps1`, `uninstall.ps1`, `install-common.ps1` | 설치·제거. `-DryRun` 지원. 게임 원본 파일은 바꾸지 않음 |
| `build.ps1` | 번역표·pak 빌드(`build/`)와 런처 컴파일(`bin/`) |
| `tools/build_mod.py` | 설치된 게임의 영어 번역표를 읽어 그 판에 맞는 한글 번역표와 모드 pak을 만듦 |
| `tools/locres.py`, `tools/pak.py` | 언리얼 `.locres` 읽기/쓰기, `.pak` 읽기/쓰기 (외부 도구 없이) |
| `tools/review_chunks.py`, `tools/review_apply.py`, `tools/unify_terms.py` | 검증용 묶음 만들기, 검증 결과를 수정으로 바꾸기, 이름·직함 통일 |
| `translation/upstream/ko-KR.jsonl` | 커뮤니티 번역표 원본(릴리스 20261023의 `ko-KR` 번역표를 텍스트로 풀어 둔 것, 47,065행). 고치지 않음 |
| `translation/fixes/*.jsonl` | 수정. 줄마다 키, 고친 문장, 이전 문장, 이유 |
| `translation/added.jsonl` | 커뮤니티 번역표에 없던 행의 번역 |
| `translation/changed_ok.jsonl` | 게임 업데이트로 영어가 바뀌었지만 한글이 여전히 맞다고 확인된 행 |
| `translation/keep_english.jsonl`, `translation/terms.jsonl` | 영어로 두는 행의 규칙, 통일한 이름·직함 목록 |
| `review/` | 검증 지침, 61개 묶음의 검증 결과, [검증 보고서](review/README.md) |
| `mod/` | `mod.json`, 한글 글꼴(더잠실체 4종) |

`work/`(게임에서 꺼낸 영어 문장과 작업 파일), `build/`, `bin/`, `upstream/`(커뮤니티 패치 사본)은 git에 넣지 않습니다.

## 번역표 현황 (게임 1.16.405 기준)

| | 행 |
|---|---:|
| 게임의 영어 문장 | 47,106 |
| 한글로 표시 | 44,131 |
| — 커뮤니티 번역 그대로 | 38,627 |
| — 검증으로 고침 | 5,242 |
| — 영어가 바뀌었지만 한글이 맞다고 확인 | 199 |
| — 새로 번역 | 63 |
| 일부러 영어로 둠: 항성계·행성 이름 | 2,841 |
| 영어로 둠: 숫자·날짜·디버그 문구(커뮤니티 표에서 깨져 있던 것) | 115 |

무엇을 어떻게 검증했고 무엇이 한계인지는 [review/README.md](review/README.md)에 있습니다.

## 커뮤니티 한글패치와 다른 점

- 런처로 언어를 바꿉니다. 모드 켜기/끄기와 게임 언어 설정을 런처가 함께 처리하고, 설치 직후 첫 실행부터 한글로 나옵니다
  (게임은 새 모드를 처음 본 실행에서는 목록에만 올리고 다음 실행부터 읽는데, 런처가 목록 항목을 완성해서 적어 둡니다).
- 게임 판에 맞춰 번역표를 다시 만듭니다. 영어가 바뀐 문장은 틀린 한글 대신 영어로 보입니다.
- 번역표 5,242행을 고쳤습니다(오역, 이름·직함 통일, 깨진 자리표시자 등).
- 항성계·행성 이름은 영어로 표시합니다(기계 음차로 깨진 이름이 많아서).
- 커뮤니티 패치가 덮어쓰던 EULA·개인정보 처리방침 파일과 디버그용 `ko-KP` 번역표는 넣지 않았습니다.
- Steam 창작마당 구독 방식이 아니라 게임 폴더의 `Mods`에 직접 설치합니다.

## 출처와 라이선스

- 한글 번역: MechWarrior 5 비공식 한글패치 팀(angel606k, Tari_Tomo 및 참여자들), MIT 라이선스.
  원본 저장소 <https://github.com/angel606k/Mechwarrior-5-Korean-Localization>
- 글꼴: 더잠실체(TheJamsil, 롯데쇼핑㈜ 롯데마트사업부). 커뮤니티 패치에 들어 있던 파일을 고치지 않고 그대로 씁니다(`mod/fonts/`).
  산돌구름의 글꼴 안내(<https://www.sandollcloud.com/free-font/18121/TheJamsil-OTF>)에는 OFL(Open Font License)로 올라 있고,
  저작권자 표시와 라이선스 안내를 함께 넣으면 다른 소프트웨어와 묶어 재배포할 수 있으며 글꼴 자체를 유료로 팔 수는 없다고 되어 있습니다.
  제작사의 라이선스 전문은 이 작업에서 읽지 않았습니다. 이 글꼴 파일에는 저장소의 MIT 라이선스가 적용되지 않습니다.
- MechWarrior 5: Mercenaries는 Piranha Games의 게임입니다. 이 저장소에는 게임 파일이나 게임의 영어 문장이 들어 있지 않습니다.

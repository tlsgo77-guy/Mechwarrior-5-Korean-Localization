# MW5-KR — MechWarrior 5: Mercenaries 한국어 런처

MechWarrior 5: Mercenaries(Steam)를 한국어로 실행하는 모드와 언어 선택 런처입니다.
BattleTech-KR과 같은 방식으로, 런처에서 언어를 고르고 [게임 시작]을 누르면 됩니다.

번역은 커뮤니티 한글패치
([angel606k/Mechwarrior-5-Korean-Localization](https://github.com/angel606k/Mechwarrior-5-Korean-Localization),
릴리스 `V1.1_20261023`)를 바탕으로 하고, 그 번역표 전체를 Claude Sonnet 5.6으로 검증해 고친 것입니다.

- 확인한 게임 판: 1.16.405 (Steam)
- 이 판: [VERSION](VERSION)

## 빠른 시작

**배포판(권장)**: [Releases](https://github.com/tlsgo77-guy/Mechwarrior-5-Korean-Localization/releases)에서
`MW5-KR-<판>.zip`을 받아 풀고 `install.cmd`를 실행합니다. Python이 필요 없습니다.

**소스에서**: 설치된 게임 판에 맞춰 번역표를 직접 만들어 설치합니다.

```powershell
powershell -ExecutionPolicy Bypass -File .\install.ps1     # 빌드 + 설치
```

바탕 화면의 **MechWarrior 5 한국어 런처**를 열어 언어를 고르고 [게임 시작].
제거는 `uninstall.ps1`. 자세한 내용은 [docs/사용법.md](docs/사용법.md).

**업데이트**: 런처의 [업데이트]를 누르면 새 릴리스가 있는지 확인하고, 있으면 한글 모드(번역표와 글꼴)만 내려받아 바꿉니다.
새 판이 있으면 버튼이 노란색으로 바뀝니다. 이를 위해 런처는 열릴 때 한 번 GitHub에 최신 판 번호를 묻고,
내려받기는 버튼을 눌러 동의했을 때만 합니다. 1.0.x에는 이 버튼이 없으므로 1.1.0 이상을 한 번 설치해야 합니다.
런처 자체는 이 버튼으로 바뀌지 않습니다. 더 새 런처가 나와 있으면 런처가 창 맨 아래에 문구로 알려 주며(런처 1.1.3부터),
그때는 배포판을 받아 `install.cmd`를 다시 실행합니다.

소스에서 빌드할 때 필요한 것: Windows, Python 3 (번역표·pak 빌드), .NET Framework 4 (런처 컴파일; Windows에 들어 있음).

## 무엇이 들어 있나

| 경로 | 내용 |
|---|---|
| `launcher/` | 언어 선택 런처(C# WinForms). 한국어면 모드를 켜고, 다른 언어면 끄고, 게임 언어 설정을 맞춘 뒤 Steam으로 게임을 시작. [업데이트]로 새 릴리스의 한글 모드를 받아 바꿈. 더 새 런처가 나와 있으면 창에 문구로 알림 |
| `install.ps1`, `uninstall.ps1`, `install-common.ps1` | 설치·제거. `-DryRun` 지원. 게임 원본 파일은 바꾸지 않음 |
| `build.ps1` | 번역표·pak 빌드(`build/`)와 런처 컴파일(`bin/`) |
| `tools/build_mod.py` | 설치된 게임의 영어 번역표를 읽어 그 판에 맞는 한글 번역표와 모드 pak을 만듦 |
| `tools/locres.py`, `tools/pak.py` | 언리얼 `.locres` 읽기/쓰기, `.pak` 읽기/쓰기 (외부 도구 없이) |
| `tools/review_chunks.py`, `tools/review_apply.py`, `tools/recheck_apply.py`, `tools/unify_terms.py` | 검증용 묶음 만들기, 검증 결과를 수정으로 바꾸기, 수정을 다시 읽은 결과 반영, 이름·직함 통일 |
| `translation/upstream/ko-KR.jsonl` | 커뮤니티 번역표 원본(릴리스 20261023의 `ko-KR` 번역표를 텍스트로 풀어 둔 것, 47,065행). 고치지 않음 |
| `translation/fixes/*.jsonl` | 수정. 줄마다 키, 고친 문장, 이전 문장, 이유 |
| `translation/added.jsonl` | 커뮤니티 번역표에 없던 행의 번역 |
| `translation/changed_ok.jsonl` | 게임 업데이트로 영어가 바뀌었지만 한글이 여전히 맞다고 확인된 행 |
| `translation/keep_english.jsonl`, `translation/terms.jsonl` | 영어로 두는 행의 규칙, 통일한 이름·직함 목록 |
| `review/` | 검증 지침, 61개 묶음의 검증 결과, 수정을 다시 읽은 결과(`fixcheck/`), [검증 보고서](review/README.md) |
| `mod/` | `mod.json`, 한글 글꼴(더잠실체 4종)과 그 사용 규정 전문 |
| `tools/package.py` | 빌드 결과로 배포판 zip(`dist/`)을 만듦 |

`work/`(게임에서 꺼낸 영어 문장과 작업 파일), `build/`, `bin/`, `dist/`, `upstream/`(커뮤니티 패치 사본)은 git에 넣지 않습니다.

## 번역표 현황 (게임 1.16.405 기준)

| | 행 |
|---|---:|
| 게임의 영어 문장 | 47,106 |
| 한글로 표시 | 44,131 |
| — 커뮤니티 번역 그대로 | 37,640 |
| — 검증으로 고침 | 6,255 |
| — 영어가 바뀌었지만 한글이 맞다고 확인 | 173 |
| — 새로 번역 | 63 |
| 일부러 영어로 둠: 항성계·행성 이름 | 2,841 |
| 영어로 둠: 숫자·날짜·디버그 문구(커뮤니티 표에서 깨져 있던 것) | 115 |

무엇을 어떻게 검증했고 무엇이 한계인지는 [review/README.md](review/README.md)에 있습니다.

## 커뮤니티 한글패치와 다른 점

- 런처로 언어를 바꿉니다. 모드 켜기/끄기와 게임 언어 설정을 런처가 함께 처리하고, 설치 직후 첫 실행부터 한글로 나옵니다
  (게임은 새 모드를 처음 본 실행에서는 목록에만 올리고 다음 실행부터 읽는데, 런처가 목록 항목을 완성해서 적어 둡니다).
- 게임 판에 맞춰 번역표를 다시 만듭니다. 영어가 바뀐 문장은 틀린 한글 대신 영어로 보입니다.
- 번역표 6,255행을 고쳤습니다(오역, 이름·직함·용어 통일, 깨진 자리표시자 등). 고친 문장은 전부 한 번 더 읽어 확인했습니다.
  그 뒤 무작위 400문장을 다시 읽어 남은 오류를 재 보았습니다: 중대한 오역은 없었고, 문장의 약 8.5%에 작은 문제(뜻이 조금 다름 2.4%,
  이름·용어 표기 3.7%, 띄어쓰기·오탈자 2.1%)가 남아 있는 것으로 추정됩니다. 표본에서 나온 것과 이름·용어 표기는 1.1.4와 1.1.5에서 고쳤습니다.
- 항성계·행성 이름은 영어로 표시합니다(기계 음차로 깨진 이름이 많아서).
- 커뮤니티 패치가 덮어쓰던 EULA·개인정보 처리방침 파일과 디버그용 `ko-KP` 번역표는 넣지 않았습니다.
- Steam 창작마당 구독 방식이 아니라 게임 폴더의 `Mods`에 직접 설치합니다.

## 출처와 라이선스

- 한글 번역: MechWarrior 5 비공식 한글패치 팀(angel606k, Tari_Tomo 및 참여자들), MIT 라이선스.
  원본 저장소 <https://github.com/angel606k/Mechwarrior-5-Korean-Localization>
- 글꼴: 더잠실체(TheJamsil, 롯데쇼핑㈜ 롯데마트사업부). 커뮤니티 패치에 들어 있던 파일을 고치지 않고 그대로 씁니다(`mod/fonts/`).
  저작권자의 사용 규정(<http://company.lottemart.com/company/font_jamsil.asp>, 2027-01-01 확인)은 무료 사용을 허용하고,
  저작권자 안내와 규정 전문을 함께 넣으면 다른 소프트웨어와 묶어 재배포할 수 있다고 하며, 글꼴을 고치거나 다른 포맷으로 바꾸는 것과
  글꼴 자체를 유료로 파는 것을 금지합니다. 그 전문을 `mod/fonts/TheJamsil-LICENSE.txt`에 두었고 모드 폴더와 배포판에도 함께 들어갑니다.
  모드 pak에는 글꼴 파일이 내용 그대로 들어가고, 게임이 읽는 이름(`.ufont`)만 다릅니다. 게임 모드에 넣는 경우를 규정이 따로 다루지는 않으므로
  위 판단은 규정 문구에 대한 이 작업의 해석입니다. 이 글꼴 파일에는 저장소의 MIT 라이선스가 적용되지 않습니다.
- MechWarrior 5: Mercenaries는 Piranha Games의 게임입니다. 이 저장소에는 게임 파일이나 게임의 영어 문장이 들어 있지 않습니다.

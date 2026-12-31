# 번역 검증 지침 (검수자용)

MechWarrior 5: Mercenaries 의 비공식 한국어 번역표(커뮤니티 번역, 약 47,000 행)를 게임의 영어 원문과 대조해 검증하는 일입니다.
당신은 그중 한 묶음을 맡았습니다. **번역을 고치는 것이 아니라 틀린 곳을 찾아 적는 일**입니다.

## 읽을 파일

- 맡은 묶음: 프롬프트에 적힌 `work/review/chunks/<이름>.jsonl`. 한 줄이 한 행입니다.
  `{"id": 번호, "en": "영어 원문", "ko": "지금의 한국어", "key": "네임스페이스/키 (있을 때만)", "n": 같은 문장을 쓰는 항목 수 (2 이상일 때만)}`
- `key` 는 문맥의 실마리입니다. 예: `MechWarriorEditor/EnemyKuritaMale_died_crit_01` 은 쿠리타 소속 남성 적 파일럿의 전투 중 대사.
- 파일이 크면 여러 번에 나눠 끝까지 읽습니다. **모든 행을 빠짐없이 읽어야 합니다.** 읽지 못한 행이 있으면 보고에 적습니다.

## 무엇을 찾나

행마다 영어와 한국어를 나란히 읽고, 아래에 해당하면 적습니다.

| type | 뜻 |
|---|---|
| `meaning` | 뜻이 다름 (오역, 반대 뜻, 숫자·단위·방향·대상·주어가 틀림, 다른 문장의 번역이 들어감) |
| `omission` | 원문에 있는 내용이 빠짐 (문장·절·중요한 낱말) |
| `addition` | 원문에 없는 내용이 들어감 |
| `placeholder` | `{0}` `{Name}` 같은 자리표시자, `<Tag>…</>` 같은 태그, `|plural(…)` 같은 서식, 줄바꿈(`\r\n`)의 개수가 원문과 다르거나 깨짐 |
| `untranslated` | 번역해야 할 영어가 그대로 남음 (고유명사·모델명·약어는 해당 없음) |
| `term` | 아래 용어집과 다른 표기, 같은 묶음 안에서 같은 이름을 다르게 적음 |
| `typo` | 오탈자, 띄어쓰기·조사 오류, 깨진 글자, 문장이 중간에 끊김 |
| `style` | 한 문장 안에서 말투가 섞임, 뜻은 맞지만 읽기 어려울 만큼 어색한 번역투 |

적지 않는 것:

- 취향 차이. 뜻이 맞고 자연스러우면 다른 표현이 더 좋아 보여도 적지 않습니다.
- 의역. 게임 대사는 의역이 정상입니다. 뜻과 어조가 유지되면 통과입니다.
- 음차 방식 자체 (예: Mech → 메크). 아래 용어집이 기준입니다.
- 존댓말/반말의 선택 (화자에 따라 다름). 한 문장 안에서 섞였을 때만 `style`.
- 영어 그대로인 고유명사, 메크 변형명(`CPLT-C1`), 무기 약어(`LRM`, `PPC`, `AC/20`).

심각도 `sev`:

- `major`: 플레이어가 잘못 알게 되거나(뜻·숫자·대상이 틀림) 내용이 크게 빠졌거나, 화면이 깨질 수 있음(자리표시자·태그).
- `minor`: 그 밖 (오탈자, 용어 표기, 어색함, 사소한 누락).

## 용어집 (이 번역이 쓰는 표기)

| 영어 | 한국어 |
|---|---|
| 'Mech, BattleMech | 메크, 배틀메크 |
| MechWarrior | 멕워리어 |
| Commander | 사령관 |
| Inner Sphere | 이너스피어 |
| Periphery | 변경 우주 |
| Star League, SLDF | 성간 연대, 성간 연대 방위군 |
| Clan, Clan Wolf, Clan Jade Falcon … | 클랜, 클랜 울프, 클랜 제이드 팰컨 … ("클랜"이 앞) |
| Federated Suns | 항성 합중국 |
| Draconis Combine | 드라코니스 연맹 |
| Capellan Confederation | 카펠란 연합 |
| Lyran Commonwealth | 라이란 연방 |
| Free Worlds League | 자유 행성 연대 |
| Federated Commonwealth | 연방 공화국 |
| Free Rasalhague Republic | 자유 라살하그 공화국 |
| House Kurita / Davion / Steiner / Liao / Marik | 쿠리타 / 다비온 / 스타이너 / 랴오 / 마릭 가문 |
| ComStar, Word of Blake | 컴스타, 워드 오브 블레이크 |
| DropShip, JumpShip | 강습상륙함, 도약선 |
| C-Bills | C-빌 |
| Lance, lancemate | 랜스, 랜스메이트(랜스원) |
| Light / Medium / Heavy / Assault (메크 급) | 경량 / 중형 / 헤비(또는 중량) / 강습 |
| Ballistic / Energy / Missile | 탄도 / 에너지 / 미사일 |
| Armor / Structure | 장갑 / 구조 |
| Torso, Cockpit | 몸통, 조종석 |
| Heat Sink, Jump Jet | 히트 싱크, 점프젯 |
| Archon, Coordinator, Chancellor | 집정관, 조율자, 총리 |
| Star Colonel | 성대령 |
| Precentor, Precentor Martial, Primus | 프리센터, 군사 선창자, 프리무스 |
| Captain-General, Kanrei | 최고사령관, 관령 |
| Liao (인명), Fusiliers | 랴오, 퓨질리어 |
| freebirth (클랜의 욕설) | 잡생 |
| Arena | 아레나 |
| Conflict Zone | 분쟁 지역 |

둘 다 쓰이는 표기 (어느 쪽이든 적지 않음): Reputation 명성/평판, Salvage 회수/인양, Tonnage 중량/톤수, Tier 등급/티어.

용어집에 없는 이름·칭호의 표기가 의심스러우면, `term` 으로 적기 전에 Grep 도구로 `work/review/chunks` 폴더 전체에서
그 영어 낱말을 찾아 **번역표 전체에서 가장 많이 쓰인 표기**를 확인하고 그것을 기준으로 삼습니다 (묶음 하나만 보고 판단하지 않음).
확인하지 못했으면 `term` 으로 적지 않습니다. 띄어쓰기만 다른 것(자유 행성 연대 / 자유행성연대)은 적지 않습니다.

## 적는 형식

결과는 프롬프트에 적힌 `review/findings/<이름>.jsonl` 에 Write 도구로 씁니다 (UTF-8, 한 줄에 JSON 하나). 다른 파일은 만들거나 고치지 않습니다.

`chunk_NNN` 묶음 — 문제가 있는 행만 적습니다.

```
{"id": 11390, "sev": "major", "type": "meaning", "why": "원문은 '오늘은 안 죽는다'인데 '오늘 죽겠다'로 번역됨", "fix": "오늘은 안 죽어! 탈출한다!"}
```

`changed_NNN` 묶음 — 번역한 뒤에 **영어 원문이 바뀐 행**입니다. 지금의 한국어가 지금의 영어와 맞는지 **모든 행에** 판정을 적습니다.

```
{"id": 13, "verdict": "ok"}
{"id": 27, "verdict": "fix", "sev": "major", "type": "meaning", "why": "원문은 Heavy Gauss Rifle 인데 '경량 가우스 라이플'", "fix": "헤비 가우스 라이플용 탄약 0.5톤."}
```

- 사소한 표현 차이만 있고 뜻이 지금의 영어와 맞으면 `ok`. 내용이 달라졌으면(대상, 숫자, 문장이 추가·삭제됨) `fix`.

공통 규칙:

- `id` 는 묶음 파일의 번호 그대로.
- `why` 는 한국어로 짧게, 무엇이 어떻게 틀렸는지 구체적으로.
- `fix` 는 그 행 **전체를 바꿔 넣을 한국어 문자열**입니다 (틀린 부분만이 아니라 문장 전체). 고치지 않는 부분은 원래 번역을 그대로 둡니다.
  자리표시자·태그·줄바꿈은 영어 원문과 똑같이 둡니다. 원래 번역의 말투(합니다/한다/해요)를 유지합니다.
- 확신이 없으면 적지 않거나, `why` 끝에 `(불확실)` 을 붙입니다. 근거 없이 추측한 수정안은 적지 않습니다.
- 한 행에 문제가 여럿이면 한 줄에 모아 적습니다 (`type` 은 가장 심각한 것, `fix` 는 모두 고친 문장).
- 문제가 하나도 없으면 빈 파일을 씁니다 (`chunk_NNN` 의 경우).

## 끝난 뒤 보고 (에이전트의 마지막 답)

다섯 줄 이내로: 읽은 행 수 / 묶음의 전체 행 수, 적은 문제 수 (major, minor 각각), 이 묶음에서 반복해서 보인 문제가 있으면 한두 가지.

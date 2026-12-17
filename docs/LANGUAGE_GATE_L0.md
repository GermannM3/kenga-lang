# Gate L0 — Language Parity & Non-ML Scenario

Дата прогона: **2026-12-18**. Отдельный Language-трек; Agent/Experience и
Native Model не затрагиваются. Документ фиксирует **фактически выполненный**
Gate L0 из `docs/KENGA_LANGUAGE_ROADMAP.md`.

## 1. Что проверяет Gate L0

1. **Parity-матрица 10 эталонных программ:** одинаковый нормализованный stdout
   (CRLF→LF), exit code 0, семантические маркеры и SHA-256 ожидаемого вывода на
   четырёх средах:
   - `wasm` — `kenga-lite emit-wasm` + `node scripts/wasm-run.mjs`;
   - `lite` — `kenga-lite run --lite`;
   - `more` — `kenga-lite run` (more-VM);
   - `native` — `kenga-lite build --kv` → standalone C99-бинарь.
2. **Жёсткие лимиты производительности:** wall-time (включая старт процесса) и
   peak RSS; превышение — fail CI. Лимиты заданы с запасом в
   `scripts/language_gate_l0_manifest.json`.
3. **Не-ML сценарий `examples/language/l0_tool.kenga`:** CLI-аргументы/коды
   возврата, файлы (write/append/read/exists в temp-dir), HTTP GET/POST к
   локальному loopback-серверу `127.0.0.1` без внешнего интернета и офлайн
   `ERR`-проверка закрытого порта. Запуск на `lite` и `native` build; для WASM
   обязателен явный отказ эмиттера (`wasm emit error`), а не тихий мусор.
4. **Сохранность языка:** self-host fixpoint (`scripts/selfhost-proof.sh`) и
   существующие smoke/CI остаются зелёными.

## 2. Результат: Gate L0 пройден

`scripts/language_gate_l0.py` → `docs/LANGUAGE_GATE_L0_REPORT.json`:
`overall_ok=true`, `programs_ok=10/10`, `tool_scenarios_ok=7/7`,
`tool_wasm_negative_ok=true`, `http_loopback_only=true`.

### 2.1 Parity-матрица (10/10, все 4 среды совпали)

| Программа | Что проверяет | Норм. bytes | stdout SHA-256 (нач.) | WASM / lite / more / native, ms | Max RSS MiB |
|---|---|---:|---|---|---:|
| `wasm_kit` | fn/recursion, while, for/break/continue/step, compound assign, bitwise, unary, assert | 32 | `41dc5f4f6094` | 63.0 / 9.0 / 34.1 / 28.0 | 36.7 |
| `wasm_f64` | f64 литералы, смешанная арифметика, сравнения, round, println | 29 | `1584a9a1ecbe` | 63.8 / 9.9 / 21.7 / 13.5 | 36.9 |
| `wasm_list` | однородные списки, len/index/assign, push, slice, for-in-list | 33 | `5554486192e2` | 65.7 / 9.6 / 23.6 / 11.2 | 36.8 |
| `wasm_str` | concat/compare/len, slice/index_of, starts_with/split, ord, to_str | 89 | `4d3ba1a8619e` | 59.6 / 9.8 / 28.5 / 23.5 | 36.9 |
| `wasm_text` | split/ord, ручной parse, сборка строк, циклы | 73 | `3a5c016e859b` | 61.8 / 9.7 / 34.1 / 23.5 | 37.0 |
| `wasm_map` | `map_new/set/get/has`, `len(map)`, смешанные ключи/значения, f64 `to_str` | 50 | `810fc600742e` | 61.0 / 8.7 / 26.0 / 23.7 | 36.9 |
| `wasm_data` | `json_parse/encode/field/at/has/len`, `json_i64/f64/str`, `dyn_len`, map, escapes | 349 | `240bd3f35499` | 63.7 / 9.7 / 45.7 / 26.1 | 36.8 |
| `agent_json` | вложенный JSON parse → mutate → encode roundtrip, bool/null, map | 698 | `a014f07c1a9e` | 63.1 / 9.4 / 108.5 / 11.3 | 37.1 |
| `json_tree` | вложенные/смешанные списки, struct↔JSON, `json_eq`, `json_set_at` | 403 | `ddfddc4e611c` | 63.8 / 9.7 / 73.4 / 23.5 | 37.0 |
| `agent_runtime` | map/JSON/dyn, строки, state machine + tool runtime, JSON snapshot | 5409 | `250b41a441d3` | 77.5 / 14.0 / 1168.0 / 15.2 | 40.1 |

Максимумы по всем 10 программам: WASM 77.5 ms / 40.1 MiB, lite 14.0 ms /
5.0 MiB, more-VM 1168.0 ms / 18.7 MiB, native 28.0 ms / 5.0 MiB. Лимиты:
WASM/lite/native ≤ 10 000 ms и ≤ 256 MiB; more-VM ≤ 60 000 ms и ≤ 512 MiB;
native build ≤ 60 000 ms; emit ≤ 60 000 ms. На текущем прогоне все лимиты
выполнены с большим запасом. `agent_runtime` — самая тяжёлая программа
(more-VM ~1.17 s).

### 2.2 `l0_tool.kenga` (7/7 сценариев, lite == native)

| Сценарий | Критерий | Результат |
|---|---|---:|
| `cli_ok` | `l0_tool cli hello-l0` → rc 0, `cli_mode=echo`, `cli_arg=hello-l0` | ok |
| `cli_missing` | нет аргумента → rc 2, `cli_missing_arg=1` | ok |
| `cli_unknown` | неизвестный режим → rc 3, `unknown_mode=nope` | ok |
| `files` | write/append/read/exists в temp-dir: `file_len=17`, `file_content_ok=1`, содержимое `alpha\nbeta\ngamma\n` | ok |
| `http_get` | loopback GET `/ping` → `http_body=pong-l0` | ok |
| `http_post` | loopback POST `/echo` body `hello-l0` → `http_body=echo:hello-l0`, сервер получил `Content-Type: text/plain` и тело | ok |
| `http_err` | закрытый loopback-порт → rc 0, `http_err=1` | ok |

HTTP-сервер поднимается только на `127.0.0.1` внутри прогона; внешняя сеть не
используется. Для `l0_tool` WASM-эмиттер ожидаемо завершается ошибкой
`wasm emit error: unknown function 'argc'` (exit 1) — файлы/сеть в WASM не
обещаны.

## 3. Найденные и исправленные языковые блокеры

При первом прогоне native build (`kenga build --kv`) выявил реальные дыры
`lower_kv`; они исправлены в этом же проходе (без big-bang rewrite и без Rust):

- **Map/JSON runtime для native emit-c:** добавлен
  `bootstrap/generated/rt_kval_json.inc.c` (KVal-теги `KV_MAP/KV_BOOL/KV_NULL`,
  map_new/set/get/has/len, JSON parse/encode/field/at/has/len/i64/f64/str/eq/
  set_at, глубокое сравнение, UTF-8 escapes) и подключён из
  `kenga/emit/rt_kval.kenga`; в `kenga/emit/lower_kv.kenga` добавлены builtins
  `map_*`, `json_*`, `dyn_*`.
- **`lower_kv` step/compound/for-continue:** добавлена поддержка `for ... step`,
  `+= -= *= /=` и корректный C `for` для range/list, чтобы `continue` не
  пропускал инкремент; это устранило зависание/провал `wasm_kit` на native.
- **HTTP для `lower_kv`:** заглушка заменена на `curl`-вызов с таймаутами 5 s /
  2 s (`k_http_request`), включая локальный loopback GET/POST; внешняя сеть не
  требуется для Gate L0.
- **Проверки:** `scripts/selfhost-proof.sh` — **OK**, fixpoint `gen0.c ==
  gen2.c` (478 193 байта, оба self-test + hello); `scripts/wasm-smoke.sh` — OK.

## 4. Как воспроизвести

```bash
# bootstrap
cc -O2 -std=c99 bootstrap/kenga_lite.c -lm -o bootstrap/bin/kenga-lite
# локально (Windows: scripts\language-gate-l0.cmd; или python ...)
python3 scripts/language_gate_l0.py
# отчёт по умолчанию: docs/LANGUAGE_GATE_L0_REPORT.json
```

- Манифест ожиданий/лимитов: `scripts/language_gate_l0_manifest.json`
  (10 программ, capabilities, markers, SHA-256/bytes, лимиты).
- Скрипты: `scripts/language_gate_l0.py`, `scripts/language-gate-l0.sh/.cmd`.
- Инструмент: `examples/language/l0_tool.kenga`.
- CI: отдельный job **`language-gate-l0`** на push/PR в
  `.github/workflows/ci.yml` (собирает `kenga-lite`, запускает gate, пишет
  отчёт в `$RUNNER_TEMP`); параллельно существующему `lite`.

## 5. Честные ограничения

- Gate L0 — **не** замена roadmap Core/Runtime/Systems; он фиксирует базовую
  parity-точку на 10 программах и один не-ML CLI/files/HTTP сценарий.
- Метрики в отчёте — с текущего хоста (Windows) и CI-раннера (Linux); это не
  ARM/GPU и не «победа над C»: бенчмарки против C/Python остаются в
  `docs/BENCH.md` с честными поражениями.
- Лимиты намеренно щедрые (10 s/256 MiB для wasm/lite/native, 60 s/512 MiB для
  more-VM) — это защита от регрессий/зависаний, а не performance-цель.
- `lower_kv` HTTP использует внешний `curl` (есть в CI ubuntu-latest и на
  текущем Windows); это MVP-путь для native, не замена полноценному stdlib.
- WASM по-прежнему не обещает файлы/сеть/`argc`/Prophet; negative-test для
  `l0_tool` фиксирует это явно.
- Вне L0: generics/typechecker, GC/ownership, потоки/atomics, package manager,
  LSP/debugger/REPL, БД/крипто — см. backlog в `docs/KENGA_LANGUAGE_ROADMAP.md`.

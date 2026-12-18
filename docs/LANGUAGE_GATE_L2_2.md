# Language Gate L2.2 — Real Programs

Дата прогона: **2026-12-18**. Отдельный Language-трек; Agent/Experience и
Native Model не затрагиваются. L2.1 заморожен тегом
`language-gate-l2.1` (`8dfa16a`), L2.0 — `language-gate-l2.0` (`000a38e`).
Спецификация: `docs/KENGA_L2_2_REAL_PROGRAMS.md`.

## 1. Результат

`scripts/language_gate_l2_2.py` → `docs/LANGUAGE_GATE_L2_2_REPORT.json`:
**overall_ok=true**, 4 проекта, **22 сценария**, **70/70 обязательных
test×env = pass**, 0 fail, 0 skipped, 18 optional WASM = `unsupported`
(явно не pass), `optional_fail=0`, `input_fail=0`, `budget_fail=0`,
`file_fail=0`.

Проверки:

- `projects_multi_module_ok`, `single_source_entries_ok` — true (у каждого
  проекта portable и platform entrypoint имеют >=3 исходных модуля; один
  исходник на сценарий);
- `all_required_pass`, `zero_required_fail`, `zero_required_unsupported`,
  `zero_skipped` — true;
- `run_stdout_parity_required_envs`, `golden_all_required_ok` — true
  (для каждого required-сценария exit/stdout/stderr совпадают на всех
  требуемых средах и с golden-манифестом);
- `file_golden_ok` — true (`file_indexer/index_ok` пишет report.txt,
  sha256 `6aea3a78…` на `lite/more/native`, 142 байта, совпадает с golden);
- `http_loopback_ok` — true (loopback-сервер получил `GET /ping` и
  `POST /echo` с `body=hello-l22`, `Content-Type:text/plain`; 6 запросов
  за прогон; внешняя сеть не использовалась);
- `runtime_error_controlled_required_envs` — true (`invalid_json`:
  lite `kenga-lite: json_parse: expected string`, more
  `kenga-lite: assert failed`, native `kenga: json_parse: expected string`;
  exit 1, stdout пуст, таймаута нет);
- `input_limits_ok`, `time_and_rss_limits_ok`, `artifact_sizes_ok` — true;
- `capability_contract_ok`, `zero_optional_fail` — true (все 18 optional
  WASM-ячеек — `unsupported` с фактической ошибкой `wasm emit error:`, ни
  одна не засчитана как pass).

### Наблюдавшиеся максимумы (этот прогон)

| Среда | max wall_ms | max RSS MiB | Исполняемый артефакт | Лимит |
|---|---|---|---|---|
| `wasm` (4 portable) | ~93 | ~37 | max `.wasm` **9 364 Б** | 10 000 мс / 256 MiB / 262 144 Б |
| `lite` | ~2 047 | ~8.8 | interpreted (`bytes=null`), host binary 283 429 Б | 10 000 мс / 256 MiB |
| `more` | ~2 121 | ~10.4 | interpreted (`bytes=null`), host binary 283 429 Б | 60 000 мс / 512 MiB |
| `native` | ~2 078 | ~5.1 | max exe **139 059 Б** | 10 000 мс / 256 MiB / 4 194 304 Б |

Максимальный исходный граф сценария: **3 645 Б / 4 файла** (`max_source`:
131 072 Б / 16 файлов); у каждого проекта минимум 3 файла на entrypoint.
Самые долгие сценарии (~2.1 с) — `http_client/bad_endpoint` (таймаут
недоступного loopback-порта), остальные существенно быстрее.

## 2. Проекты и покрытие

| Проект | Scenarios | Portable (4 env) | Platform (`lite/more/native`) |
|---|---:|---|---|
| `cli_tool` | 6 | `portable` | `echo`, `stats`, `stats_invalid` (exit 4), `missing_args` (exit 2), `unknown_command` (exit 3) |
| `json_analyzer` | 5 | `portable` | `file_summary`, `missing_file` (exit 3), `missing_arg` (exit 2), `invalid_json` (runtime error) |
| `http_client` | 6 | `portable` | `get_ping`, `post_echo`, `bad_endpoint` (exit 4), `missing_args` (exit 2), `missing_body` (exit 2) |
| `file_indexer` | 5 | `portable` | `index_ok` (+ golden report.txt), `missing_manifest` (exit 3), `missing_data_file` (exit 4), `missing_args` (exit 2) |

Исходники: `tests/apps_l2_2/{cli_tool,json_analyzer,http_client,file_indexer}`
(17 `.kenga`-файлов); никаких backend-specific вариантов. Фикстуры
(JSON-документ/битый JSON, файлы индексатора) создаются во временных
каталогах runner’а; golden-ответы и `report.txt` зафиксированы в манифесте.

## 3. Что изменено в языке/контракте

- L2 front-end (`bootstrap/kenga_l2.c`) расширен типами платформенных
  builtin’ов, нужных приложениям: `write_file(path,str)->i64`,
  `append_file(path,str)->i64`, `http_request(method,url,body,headers)->str`,
  `read_line()->str` (ранее typechecker L2 отвергал `write_file` и
  `http_request` как unknown function). Runtime/backend’ы не менялись.
- `file_indexer` использует manifest-файл вместо нового `list_dir`.
- L2.2 не переписывает архитектуру и не вводит per-backend реализаций;
  приложения доказали, что L2.0/L2.1-модули и типы пригодны для реальных
  сценариев.

## 4. Воспроизведение, CI и регрессия

```bash
cc -O2 -std=c99 bootstrap/kenga_lite.c -lm -o bootstrap/bin/kenga-lite
python3 scripts/language_gate_l2_2.py
```

- Манифест: `scripts/language_gate_l2_2_manifest.json` (22 сценария,
  fixtures, `optional_envs`, limits, ожидаемые input/expected).
- Скрипты: `scripts/language_gate_l2_2.py`, обёртки
  `scripts/language-gate-l2-2.sh/.cmd`; CI job **`language-gate-l2-2`** на
  push/PR.
- Регрессия после изменений: `selfhost-proof.sh`, `wasm-smoke.sh`,
  `language_gate_l0.py`, `language_gate_l1.py`, `language_gate_l2.py`,
  `language_gate_l2_1.py` — все зелёные; baseline-отчёты L0–L2.1 не
  изменяются.

## 5. Ограничения

- 22 сценария — доказательная выборка, а не гарантия отсутствия всех
  дефектов; внешняя сеть и реальные БД/файловые системы вне рамок (loopback
  HTTP и temp-файлы).
- WASM по-прежнему MVP: платформенные адаптеры для него `unsupported` (не
  pass); переносимая логика обязательна и проверена на всех 4 средах.
- У `lite/more` нет отдельного собираемого артефакта приложения —
  фиксируется `interpreted` + размер host-бинарника и исходников; это не
  приравнивается к native/wasm artifact.
- OOP Level A не входит в L2.2; следующий кандидат — отдельный Gate по ADR
  (`docs/ADR_OOP_DESIGN.md`).

# Kenga L2.2 — Real Programs Contract

Дата: **2026-12-18**. Спецификация Language Gate **L2.2** (Real Programs).
L2.0 и L2.1 остаются baseline-тегами `language-gate-l2.0` (`000a38e`) и
`language-gate-l2.1` (`8dfa16a`). L2.2 проверяет не отдельные конструкции, а
прикладные программы из нескольких модулей.

## 1. Четыре контрольных проекта

Все проекты лежат в `tests/apps_l2_2/`; у каждого есть переносимый core и
платформенный адаптер. Каждый entrypoint тянет **не менее 3 исходных модулей**
(root + минимум 2 импортируемых), без дублирования исходников под backend’ы.

| Проект | Модули | Переносимый core (все 4 среды) | Платформенный адаптер (`lite/more/native`, WASM — unsupported) |
|---|---|---|---|
| `cli_tool` | `parse`, `format`, `core`, `portable`/`main` | `echo`, `stats` CSV, ошибки разбора чисел | `argc/arg`: команды `echo`, `stats`, детерминированные exit 2/3/4 |
| `json_analyzer` | `format`, `core`, `portable`/`main` | разбор JSON, сумма массива, meta, глубокое `json_eq` | чтение JSON-файла, обработка отсутствующего аргумента/файла, ошибка `json_parse` |
| `http_client` | `format`, `core`, `portable`/`main` | разбор JSON-ответов GET/POST, обработка `ERR:` | `http_request` к loopback `127.0.0.1`: GET `/ping`, POST `/echo`, недоступный порт, ошибки аргументов |
| `file_indexer` | `tokenizer`, `core`, `portable`/`main` | bytes/lines/words/count_term, форматирование отчёта | чтение manifest-списка файлов, запись отчётного файла, ошибки отсутствующего manifest/файла/аргументов |

### CLI-инструмент

`main.kenga` принимает `arg(1)` как команду:
- `echo <text>` → `echo:<text>`, exit 0;
- `stats <csv>` → `stats:n=...;total=...;max=...`, exit 0;
- неверное число в CSV → `error=invalid_number:field_N`, exit 4;
- нет команды/аргумента → `error=missing_command` / `error=missing_text` / `error=missing_numbers`, exit 2;
- неизвестная команда → `error=unknown_command:<cmd>`, exit 3.

### JSON-анализатор

`main.kenga` читает JSON-файл из `arg(1)` и печатает:
```
json:name=kenga;n=5;sum=14;tag=l2;ok=1
json:eq=1
```
Отсутствующий аргумент → `error=missing_path` (exit 2); отсутствующий файл →
`error=missing_file` (exit 3). Некорректный JSON `{bad` даёт контролируемую
runtime-ошибку `json_parse` (точные сообщения по средам фиксируются в
манифесте, как в L1).

### HTTP-клиент

`main.kenga`:
- `GET <url>` → `http:service=kenga-http;status=ok;n=3;sum=12` для
  `/ping`; при `ERR:` → `http_error=1`, exit 4;
- `POST <url> <body>` → `http:method=POST;body=hello-l22;len=9`;
- нет метода/URL → `error=missing_args`, exit 2; POST без body →
  `error=missing_body`, exit 2; неизвестный метод → `error=unknown_method`, exit 3.

Сеть — только loopback `127.0.0.1`; runner поднимает локальный HTTP-сервер и
пишет журнал запросов (метод, путь, body, Content-Type). Внешняя сеть не
используется. Для `lite/more/native` запросы обязательны; WASM — `unsupported`.

### Файловый индексатор

`list_dir` в языке отсутствует, поэтому индексатор получает manifest-файл со
списком путей (по одному на строку):
`indexer <manifest> <report_out> <term>`.

- читает файлы из manifest, считает bytes/lines/words/вхождения term;
- печатает `total:files=...;lines=...;words=...;bytes=...;hits=...;term=...`
  и `report_written=1`;
- пишет отчёт `file=<basename>;lines=...;words=...;bytes=...;hits=...` +
  итоговую строку в `<report_out>`; runner сверяет файл с golden-содержимым;
- отсутствующий manifest → `error=missing_manifest` (exit 3), отсутствующий
  файл из manifest → `error=missing_data_file` (exit 4), нет аргументов →
  `error=missing_args` (exit 2).

## 2. Capability-контракт

- Переносимые core-entrypoints (`portable.kenga`) обязательны на всех 4
  средах: `wasm`, `lite`, `more`, `native`.
- Платформенные адаптеры (`main.kenga`, `argc/arg`, файлы, HTTP) обязательны
  на `lite`, `more`, `native`.
- WASM MVP не имеет `argc/arg`, файлов и сети; для платформенных сценариев
  WASM имеет статус **`unsupported`** (не `pass`, не входит в required
  cells). Runner проверяет, что `emit-wasm` действительно завершился
  ошибкой `wasm emit error:` (а не молча пропустил или случайно собрал).
- Любой optional-WASM `pass` или отсутствие явной ошибки — fail
  `capability_contract_ok`.
- Один исходник на сценарий: все требуемые среды запускают один и тот же
  файл проекта; никаких backend-specific файлов или заглушек нет.

## 3. Golden, негативные сценарии и HTTP

- Для каждого required test×env в манифесте зафиксированы точные
  `exit/stdout/stderr` (нормализация только CRLF→LF).
- Все ответы приложения и ошибки прикладного уровня детерминированы и
  одинаковы на `lite/more/native`; проверяется parity stdout/exit/stderr.
- Golden-файл `index_ok` (`report.txt`) сверяется побайтово после
  CRLF→LF-нормализации на всех трёх платформенных средах; в отчёте хранятся
  bytes/sha256.
- Loopback-сервер проверяет, что реально пришли `GET /ping` и
  `POST /echo` с `hello-l22` и `Content-Type: text/plain`.
- `json_analyzer/invalid_json` — контролируемая runtime-ошибка (exit != 0,
  пустой stdout, точный stderr по каждой среде, без таймаута).
- Прикладные ошибки (нет аргумента/файла/команды, плохие числа) возвращают
  ненулевой код из `main`, печатают golden-строку и не являются runtime
  падением.

## 4. Измерения и лимиты

Лимиты заданы в `scripts/language_gate_l2_2_manifest.json`:

| Лимит | Значение |
|---|---|
| `wasm`, `lite`, `native` | 10 000 мс / 256 MiB |
| `more` | 60 000 мс / 512 MiB |
| `emit_timeout_ms` / `build_timeout_ms` | 60 000 мс |
| `max_source_bytes_per_scenario` | 131 072 байт |
| `max_source_files_per_project` | 16 файлов |
| `min_project_modules` | 3 файла на entrypoint |
| `max_wasm_artifact_bytes` | 262 144 байт (размер `.wasm`) |
| `max_native_artifact_bytes` | 4 194 304 байт (исполняемый файл) |

Для каждой required-ячейки измеряются `wall_ms`, `peak_rss_mib` (wait4 на
Linux CI, psutil на Windows при наличии), `source_bytes/files/modules` по
графу импортов entrypoint, `data_bytes` сгенерированных фикстур и артефакт:
- `wasm` — `{kind:"wasm", bytes}` (hex/2);
- `native` — `{kind:"native_exe", bytes}` (размер собранного бинарника);
- `lite`/`more` — `{kind:"interpreted", bytes:null, host_binary_bytes}` +
  `source_bytes` (отдельного бинарного артефакта у интерпретируемой среды
  нет — это фиксируется честно, а не выдаётся за собранный exe).

## 5. Что вне L2.2

- OOP Level A (методы на `struct` + инкапсуляция) — следующий отдельный
  Gate/ADR, см. `docs/ADR_OOP_DESIGN.md`; в L2.2 кода ООП нет.
- `list_dir` и другие новые platform builtins не вводятся; индексатор
  работает по manifest-списку.
- Отдельная компиляция модулей, package manager, generics, GC/ownership,
  потоки, FFI, toolchain — backlog roadmap.

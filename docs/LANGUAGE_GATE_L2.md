# Language Gate L2.0 — Module & Type Contract

Дата прогона: **2026-12-18**. Отдельный Language-трек; Agent/Experience и
Native Model не затрагиваются. Спецификация:
`docs/KENGA_L2_MODULE_TYPE_CONTRACT.md`. L1 зафиксирован тегом
`language-gate-l1` (коммит `8a407b2`) и не изменялся.

## 1. Результат

`scripts/language_gate_l2.py` → `docs/LANGUAGE_GATE_L2_REPORT.json`:
**overall_ok=true**, 29 тестов, **116/116 обязательных ячеек test×env = pass**,
0 fail, 0 unsupported, 0 skipped. Все 4 среды (`wasm`, `lite`, `more`,
`native`) обязательны для каждого теста.

- 6 положительных программ: одинаковый нормализованный stdout на всех 4
  средах (проверяется `run_stdout_parity_4env`).
- 23 негативных теста: каноническая ошибка компиляции
  `kenga: compile error[L2-...]`, exit 1, пустой stdout, одинаковый stderr
  на всех 4 средах (проверяется `compile_error_canonical_4env`).
- Для каждого test×env в отчёте есть `expected`, `actual`
  (exit/stdout/stderr/stage/wall_ms) и `status`; нормализация только CRLF→LF.

## 2. Состав `tests/conformance_l2/` (29 тестов + фикстуры)

| Категория | Тесты | Что проверяется |
|---|---|---|
| `modules/` положительные | `basic_namespace`, `selective_alias`, `nested_graph` | `module`/`export fn`/`import ... as`/`import { ... } from`, приватные helper внутри модуля, рекурсия, строки, дедупликация одного модуля при двух импортах, граф из двух уровней |
| `modules/` отрицательные | `alias_conflict`, `circular_import`, `duplicate_alias`, `duplicate_export`, `legacy_import_rejected`, `missing_module`, `private_member`, `private_unqualified`, `unknown_alias`, `import_non_module_file` | видимость экспортов, приватность, циклы, отсутствующий файл, отсутствие `module`-заголовка, конфликты имён/alias, запрет legacy import в L2 |
| `types/` положительные | `typed_modules`, `dyn_boundary`, `collections_local` | сигнатуры `i64`/`f64`/`str`, рекурсия, `round`, явное расширение `x * 1.0`, UTF-8 строки, `dyn` + JSON accessors, локальные `list`/`map` с изменением/индексацией |
| `errors/` отрицательные | `type_arg`, `type_arity`, `type_assign`, `type_dyn_return`, `type_let`, `type_main`, `type_missing_return`, `type_no_implicit_i64_f64`, `type_op`, `type_return`, `type_sig_missing`, `type_unknown_fn`, `type_unknown_ident` | типы аргументов/возврата/let/assign, арность, отсутствие аннотаций, запрет неявных преобразований, `dyn` без сужения, операторы, `main`, неизвестные имена |

Фикстуры лежат в `tests/conformance_l2/modules/fixtures/`; они не считаются
отдельными тестами.

## 3. Канонические ошибки (примеры из манифеста)

```
L2-TYPE-ARG     argument 1 of 'm::add' expects i64, got str
L2-TYPE-ARITY   function 'm::add' expects 2 argument(s), got 1
L2-TYPE-RETURN  return type mismatch in 'bad': expected i64, got str
L2-TYPE-LET     variable 'x' expects i64, got str
L2-TYPE-ASSIGN  assignment to 'x' expects i64, got str
L2-TYPE-OP      operator '+' cannot combine i64 and str
L2-TYPE-SIG     parameter 'x' of 'f' requires an explicit type
L2-MOD-EXPORT   module 'math' has no exported function 'helper'
L2-MOD-CYCLE    circular import involving module 'cyc_a' (./cycle_a.kenga)
L2-MOD-MISSING  imported module not found: ./fixtures/does_not_exist.kenga
L2-MOD-HEADER   module file lacks a 'module <name>;' header
```

Ошибки не содержат абсолютных путей ОС, поэтому манифест переносим между
Windows и Linux CI. Текст полностью зафиксирован в
`scripts/language_gate_l2_manifest.json`; тест обязан совпасть точно.

## 4. Что реализовано

- **Общий front-end L2.0** `bootstrap/kenga_l2.c` (включается в
  `bootstrap/kenga_lite.c`): токенизация, разбор `module`/`import`/`export fn`,
  загрузка графа модулей с нормализацией относительных путей, дедупликация,
  обнаружение циклов, проверка видимости и конфликтов имён, проверка
  сигнатур/аннотаций/выражений/операторов/вызовов/возвратов, генерация
  плоского исходника с манглингом функций не-root модулей.
- **Интеграция в CLI** (`kenga/emit/rt_cli.kenga`,
  `bootstrap/generated/rt_cli.inc.c`): для L2-файлов `run`, `run --lite`,
  `emit-c`, `emit-wasm`, `build` вызывают резолвер; на ошибке печатается
  каноническая диагностика и exit 1; для валидного входа flatten-исходник
  передаётся существующим backend’ам через временный файл. Legacy-файлы
  обрабатываются прежним путём без изменений.
- **Никакого переписывания компилятора/runtime**: `more.kenga`, `lower_c`,
  `lower_kv`, `wasm` и runtime не менялись; L2.0 работает как входной
  контракт/резолвер перед ними.
- **L1 baseline**: тег `language-gate-l1` на `8a407b2`; L1-документы,
  манифест и тесты не изменялись.

## 5. Воспроизведение и CI

```bash
cc -O2 -std=c99 bootstrap/kenga_lite.c -lm -o bootstrap/bin/kenga-lite
python3 scripts/language_gate_l2.py
```

- Манифест: `scripts/language_gate_l2_manifest.json` (29 тестов, ожидаемые
  exit/stdout/stderr по каждой из 4 сред).
- Скрипты: `scripts/language_gate_l2.py`, `scripts/language-gate-l2.sh/.cmd`.
- CI job **`language-gate-l2`** на push/PR; L0/L1 остаются отдельными
  обязательными job’ами.
- Регрессия: `scripts/selfhost-proof.sh` (`gen0.c == gen2.c`),
  `scripts/wasm-smoke.sh`, `scripts/language_gate_l0.py`,
  `scripts/language_gate_l1.py`.

## 6. Ограничения L2.0

- L2.0 — явно включаемый слой (`module`-заголовок), а не замена legacy
  диалекта по умолчанию: это сознательный шаг, чтобы не сломать self-host
  компилятор и существующие программы.
- Проверяется контракт модулей, сигнатур и аннотаций; это не полная
  статическая типовая система. `list`/`map` не параметризованы, элементы
  коллекций и `dyn` — постепенные типы; generics, структуры/enum в модулях,
  ownership/GC, потоки, FFI, toolchain — следующие этапы roadmap.
- В L2.0 положительные программы не используют `list`-параметры функций:
  WASM dialect всё ещё не поддерживает их (известная дыра из L1/roadmap);
  это ограничение зафиксировано, а не замаскировано как pass.
- Platform-only builtins (`read_file`/`argc`/...) имеют типы в контракте, но
  их фактическая межсредовая семантика остаётся в L0/L2.2/L2.3.

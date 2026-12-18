# Language Gate L1 — Core Semantics

Дата прогона: **2026-12-18**. Отдельный Language-трек; Agent/Experience и Native
Model не затрагиваются. Спецификация: `docs/KENGA_CORE_SEMANTICS.md`.

## 1. Результат

`scripts/language_gate_l1.py` → `docs/LANGUAGE_GATE_L1_REPORT.json`:
**overall_ok=true**, 18 тестов, **71/71 обязательных ячеек test×env = pass**, 0
fail, 0 unsupported в обязательных; 1 optional unsupported (WASM для
platform-only `platform/argc_env`, явно не pass).

Среды: `wasm` (emit-wasm + Node), `lite`, `more` (more-VM), `native`
(`kenga build --kv`). Для каждого test×env в отчёте есть `expected`, `actual`
(exit/stdout/stderr/stage/wall_ms) и `status` (`pass`/`fail`/`unsupported`).
Ошибки сверяются **точно** по exit/stdout/stderr каждой среды (нормализация
только CRLF→LF), без «ненулевого exit достаточно».

## 2. Состав `tests/conformance/` (18 тестов)

| Категория | Тесты | Что проверяется |
|---|---|---|
| `core/` | `arith_control` | i64 `+ - * / %`, while, `for step`, `+=`, assert |
| `types/` | `i64_bounds`, `f64_ieee` | wrap i64/границы/знак `/ %`; IEEE NaN/Inf, f64-арифметика |
| `strings/` | `utf8_bytes`, `concat_split` | байтовый UTF‑8 len/ord/slice, пустая строка; concat/compare/index_of/starts_with/split |
| `collections/` | `list_map`, `json_nested`, `json_eq_set` | list push/index; map set/get/has/len/missing; вложенный JSON, bool/null, raw UTF‑8; json_eq, json_set_at, map update |
| `functions/` | `recursion` | рекурсия, параметры/возврат, цикл |
| `control_flow/` | `nested_loops` | вложенные while/for, break/continue, step |
| `runtime/` | `state_machine`, `platform/argc_env` | state machine + map/JSON; platform-only argc/getenv (WASM `unsupported`, не pass) |
| `errors/` | `div_zero`, `index_oob`, `invalid_json`, `json_nonfinite`, `assert_fail`, `duplicate_local` | runtime errors + duplicate-local compile error |

## 3. Точные ошибки по средам (из манифеста)

- `div_zero`: wasm `wasm-run: divide by zero`; lite `kenga-lite: division by zero`;
  more `kenga-lite: assert failed`; native `kenga: division by zero`.
- `index_oob`: wasm `wasm-run: unreachable`; lite/more `kenga-lite: index out of
  bounds`; native `kenga: index oob`.
- `invalid_json`: wasm `wasm-run: unreachable`; lite `kenga-lite: json_parse:
  expected string`; more `kenga-lite: assert failed`; native `kenga: json_parse:
  expected string`.
- `json_nonfinite`: wasm `wasm-run: unreachable`; lite/native `json_encode:
  non-finite float`; more `assert failed`.
- `assert_fail`: wasm `wasm-run: unreachable`; lite/more `kenga-lite: assert
  failed`; native `kenga: assert failed`.
- `duplicate_local` (compile error): lite stderr `kenga-lite: duplicate local
  name`; more/native `kenga-lite: assert failed`; wasm emit stdout `wasm emit
  error: duplicate local 'x'`, stderr `kenga-lite: assert failed`; exit 1.

## 4. Исправленные дефекты языка (найдены при подготовке L1)

- **Деление на ноль `i64`**: lite/more/native ранее падали SIGFPE/без
  диагностики; добавлены проверки в `rt_vm` (lite), `more.kenga` (guard),
  `rt_kval` (`k_div`/`k_mod`); деление `f64` на ноль остаётся IEEE. Заодно
  `INT64_MIN / -1` и `% -1` определены wrap-совместимо.
- **WASM OOB списка**: ранее возвращал 0; добавлены inline bounds-check с
  `unreachable` для чтения и записи `xs[i]`, плюс проверка не-конечного `f64`
  перед scalar `json_encode`.
- **JSON encode NaN/Inf**: lite/native/more/WASM теперь дают runtime error
  вместо невалидного JSON или зависания WASM.
- **Duplicate local**: для lite/more/native добавлена проверка повторного
  скалярного `let` в одном блоке. **Честное уточнение:** из-за совместимости с
  существующим self-host кодом (`more.kenga`, `native_ml.kenga` и др., где
  имена повторяются в соседних блоках/ветвях) реализована блочная область
  видимости (дубликат в одном блоке — ошибка; вложенный блок может затенять,
  соседние блоки могут переиспользовать имя). WASM-диалект по-прежнему требует
  уникальных имён в функции — это зафиксировано как dialect limit.
- **Native JSON**: `json_str` теперь требует строку (а не возвращает `""`),
  согласовано с lite/WASM/more.

## 5. Воспроизведение и CI

```bash
cc -O2 -std=c99 bootstrap/kenga_lite.c -lm -o bootstrap/bin/kenga-lite  # Linux
python3 scripts/language_gate_l1.py
```

- Манифест: `scripts/language_gate_l1_manifest.json` (18 тестов, категории,
  outcome, optional_envs, точные expected по средам).
- Скрипты: `scripts/language_gate_l1.py`, `scripts/language-gate-l1.sh/.cmd`.
- CI job **`language-gate-l1`** на push/PR (рядом с `language-gate-l0` и
  `lite`); пишет отчёт в `$RUNNER_TEMP`.
- Проверки регрессии после изменений: `scripts/selfhost-proof.sh` (fixpoint),
  `scripts/wasm-smoke.sh`, smoke-тесты Stage 4–5.9.

## 6. Ограничения

- 71 обязательная ячейка — выборка ядра L1, а не доказательство полной
  эквивалентности всех диалектов; backlog (`generics`, GC/ownership, потоки,
  FFI, toolchain, stdlib БД/крипто) остаётся в `docs/KENGA_LANGUAGE_ROADMAP.md`.
- Формулировки ошибок в разных средах пока различаются (зафиксированы точно в
  манифесте); унификация диагностики — отдельный будущий шаг.
- Platform-only `platform/argc_env` в WASM имеет статус `unsupported` (не pass);
  это осознанная граница WASM MVP.

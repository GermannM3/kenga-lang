# Language Gate OOP-A — Struct Methods

Дата прогона: **2026-12-18**. Отдельный Language-трек; L2.2 заморожен тегом
`language-gate-l2.2` (`8f750e7`). Спецификация: `docs/KENGA_OOP_A_CONTRACT.md`.

## 1. Результат

`scripts/language_gate_oop_a.py` → `docs/LANGUAGE_GATE_OOP_A_REPORT.json`:
**overall_ok=true**, **31 тест** (11 положительных + 20 негативных),
**124/124 обязательных test×env = pass**, 0 fail/unsupported/skipped,
`input_fail=0`, `budget_fail=0`.

- Все 4 среды (`wasm`, `lite`, `more`, `native`) обязательны для каждого теста.
- `run_stdout_parity_4env=true`: 11 положительных программ дают одинаковый
  нормализованный stdout на всех 4 средах.
- `compile_error_canonical_4env=true`: 20 негативных тестов дают одинаковый
  `kenga: compile error[OOP-...]`, exit 1, пустой stdout до backend’а.
- `oop_syntax_used=true`: каждый положительный граф содержит `struct`, и в
  наборе используются `impl`/методы; `input_limits_ok`, `time_and_rss_limits_ok`
  выполнены.

## 2. Покрытие

**Положительные (11):** `basic_methods`, `private_inside` (приватное поле и
приватный метод используются публичным методом того же модуля),
`value_copy` (копия при `let` и аргументе функции), `nested_access_assign`
(`o.p.a`, `o.p.b = v`, вложенный литерал), `nested_copy` (копирование внешней
структуры и вложенных полей), `method_calls_method` (self-вызовы и рекурсия
методов), `method_mutation_copy` (мутация `self` не меняет вызывающего),
`cross_module_export` (struct и методы через модуль, несколько `impl`),
`mixed_fields` (`i64/f64/str/dyn` поля + `round`/`json_i64`/`len`),
`method_returns_struct` (метод возвращает struct, цепочка через переменные),
`struct_param_return` (передача/возврат struct, изоляция мутации).

**Негативные (20):** `unknown_field`, `private_field`, `private_field_nested`,
`private_method`, `unknown_method`, `method_arity`, `method_arg_type`,
`method_return_type`, `field_type_literal`, `missing_field`,
`duplicate_field_decl`, `duplicate_method`, `recursive_struct`,
`unknown_struct_impl`, `impl_wrong_module`, `private_struct_use`,
`json_struct`, `field_assign_type`, `unknown_field_assign`,
`method_on_non_struct` — все с точными каноническими `OOP-*` ошибками в
манифесте.

## 3. Что реализовано

- `bootstrap/kenga_l2.c`: разбор `[export] struct` с private-полями и явными
  типами, `impl` методов с явным `self`, раскладка вложенных структур в
  компиляторно-определённые flat-leaf поля (не map-сахар), таблица структур/
  методов, статическая подстановка вызовов `p.method(args)`/`self.method()`
  в mangled-функции, проверка типов/приватности/арности/возврата, канонические
  `OOP-*` ошибки, вложенные литералы/пути полей, copy-хелперы и обёртки
  value-семантики. L2 typechecker запрещает `json_*`/`dyn_*` на struct.
- `bootstrap/kenga_lite.c` + generated runtime (`rt_types/arena/vm/print`):
  `StructObj.fields` переведён с `I64A` на `ValA`, чтобы lite принимал
  смешанные поля `i64/f64/str/dyn`; legacy `struct_lite` печать сохранена.
- Остальные backend’ы (`more/lower_kv/wasm`) уже поддерживали смешанные
  flat-поля; рекурсивные/вложенные структуры снижены front-end’ом. Legacy
  `struct` в файлах без `module` не менялся.

## 4. Воспроизведение, CI и регрессия

```bash
cc -O2 -std=c99 bootstrap/kenga_lite.c -lm -o bootstrap/bin/kenga-lite
python3 scripts/language_gate_oop_a.py
```

- Манифест: `scripts/language_gate_oop_a_manifest.json`; runner
  `scripts/language_gate_oop_a.py`; обёртки `scripts/language-gate-oop-a.sh/.cmd`;
  CI job **`language-gate-oop-a`**.
- Тесты: `tests/conformance_oop_a/{positive,errors,fixtures}/` (31 тест + 5
  фикстур).
- Регрессия: selfhost fixpoint (480 599 Б), wasm-smoke, L0, L1, L2.0, L2.1,
  L2.2 — зелёные; baseline-отчёты L0–L2.2 не изменяются.

## 5. Ограничения

- По согласованному объёму OOP-A: нет наследования/virtual/override,
  интерфейсов/traits, статических методов/конструкторов, `list`/`map`-полей,
  рекурсивных по значению структур, JSON-сериализации struct; вложенная
  подструктура не извлекается как самостоятельное значение (`o.p`), вызовы
  методов — на struct-переменных/параметрах/`self`, произвольные
  chained-receiver вызовы отложены.
- Legacy `struct` сохраняет reference-семантику; value-семантика OOP-A
  действует для struct в `module`-файлах.
- 31 тест — доказательная выборка OOP-A, не полная типовая система/generics.

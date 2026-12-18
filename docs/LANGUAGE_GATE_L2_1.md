# Language Gate L2.1 — Runtime Stress

Дата прогона: **2026-12-18**. Отдельный Language-трек; Agent/Experience и
Native Model не затрагиваются. L2.0 заморожен тегом
`language-gate-l2.0` (`000a38e`); L1 — `language-gate-l1` (`8a407b2`).
Спецификация L2.1: `docs/KENGA_L2_1_RUNTIME_STRESS.md`.

## 1. Результат

`scripts/language_gate_l2_1.py` → `docs/LANGUAGE_GATE_L2_1_REPORT.json`:
**overall_ok=true**, **32 теста**, **128/128 обязательных test×env = pass**,
0 fail, 0 unsupported, 0 skipped, 0 input_fail, 0 budget_fail.

Проверки отчёта:

- `all_required_pass`, `zero_required_fail`, `zero_required_unsupported`,
  `zero_skipped` — true;
- `input_limits_ok` — true;
- `time_and_rss_limits_ok` — true;
- `run_stdout_parity_4env` — true (27 положительных сценариев дают одинаковый
  нормализованный stdout);
- `compile_error_canonical_4env` — true (4 негативных compile-error сценария
  дают одинаковый `kenga: compile error[L2-...]` на всех 4 средах);
- `runtime_error_controlled_4env` — true
  (`execution/recursion_after_work_error`: controlled div0 после 100 вызовов
  рекурсии; точные сообщения по средам зафиксированы в манифесте).

### Фактические максимумы в этом прогоне

| Среда | max wall_ms | max peak RSS (MiB) | Лимит wall_ms / RSS |
|---|---|---|---|
| `wasm` (Node run) | 80.0 | 133.7 | 10 000 / 256 |
| `lite` | 279.2 | 8.5 | 10 000 / 256 |
| `more` | 778.3 | 11.8 | 60 000 / 512 |
| `native` | 38.3 | 8.3 | 10 000 / 256 |

Максимальный входной граф: **33 809 байт / 301 файл** (`over_depth_300`,
лимиты 131 072 байт / 512 файлов). Суммарное время всех 128 ячеек в этом
прогоне — около 7.3 с (без учёта emit/build, которые измеряются отдельно).
Отчёт фиксирует `actual` (exit/stdout/stderr/stage/wall_ms/peak_rss_mib) и
`measurement` для каждой ячейки; `expected`/`status`/`budget_ok` также
сохранены.

## 2. Что найдено и исправлено

1. **Предел глубины резолвера модулей.** `bootstrap/kenga_l2.c` теперь
   отслеживает активную цепочку модулей и при превышении **256** выдаёт
   каноническую `L2-MOD-DEPTH` вместо неконтролируемой рекурсии C-стека.
   Покрыто `modules/over_depth_300` и валидной цепочкой
   `modules/deep_chain_200` (ниже предела).
2. **WASM ternary `?:`.** L2.0-контракт допускал `?:` во входе, но
   `kenga/emit/wasm.kenga` не разбирал тернарник (`unexpected token in
   expression`). Добавлен разбор `?:` с `if (result <valtype>)` для
   совпадающих типов ветвей; `types/complex_expressions` теперь проходит на
   WASM наравне с остальными средами.
3. **WASM `i64` деление/остаток на `-1`.** Ранее `INT64_MIN / -1` и
   `INT64_MIN % -1` давали WASM trap `divide result unrepresentable`, хотя
   L1-семантика определяет wrap-совместимые `INT64_MIN` и `0`. В конец
   таблицы runtime-хелперов WASM добавлены два хелпера (`div`/`rem` с
   обработкой `b == -1`); деление на ноль по-прежнему даёт trap. Покрыто
   `types/boundaries_i64`: все 4 среды печатают одинаковые значения.
4. **Проверка, что flatten-подход не стал узким местом на L2.1-нагрузках.**
   Все 32 сценария укладываются в бюджеты с большим запасом; генерация
   больших графов модулей, широкая fanout-нагрузка, ромбы и 64-кратный
   повторный импорт проходят. Отдельная компиляция модулей в L2.1 не
   вводилась.

## 3. Состав

- 8 generated module-graph сценариев: цепочки 64/200/300, широкий fanout 64,
  diamond DAG 64, repeated shared 64, цикл 128, missing на глубине 129.
- 8 committed `types/`, 8 `memory/`, 8 `execution/` сценариев +
  фикстуры `execution/fixtures/chain.kenga` (64 функции) и
  `types/fixtures/typed_ops.kenga`.
- Манифест: `scripts/language_gate_l2_1_manifest.json` — 32 теста, лимиты,
  ожидаемые `input` (files/modules/source_bytes) и точные
  `expected` exit/stdout/stderr по каждой среде.
- Runner: `scripts/language_gate_l2_1.py`; обёртки
  `scripts/language-gate-l2-1.sh/.cmd`; CI job **`language-gate-l2-1`** на
  push/PR.
- OOP-дизайн без кода: `docs/ADR_OOP_DESIGN.md` (методы/инкапсуляция —
  кандидат после L2.2; наследование/классы не рекомендуются).

## 4. Воспроизведение и регрессия

```bash
cc -O2 -std=c99 bootstrap/kenga_lite.c -lm -o bootstrap/bin/kenga-lite
python3 scripts/language_gate_l2_1.py
```

Проверки после изменений: `scripts/selfhost-proof.sh` (fixpoint),
`scripts/wasm-smoke.sh`, `scripts/language_gate_l0.py`,
`scripts/language_gate_l1.py`, `scripts/language_gate_l2.py` — все зелёные;
L0/L1/L2.0-артефакты и их отчёты не изменялись (L2.0 только получил
тег-baseline).

## 5. Ограничения

- 32 сценария — выборочная стресс-матрица, а не доказательство отсутствия
  всех дефектов; OOM/stack-overflow не провоцируются намеренно, лимиты
  RAM/времени являются внешними проверками runner’а.
- L2.1 не меняет архитектуру runtime/компилятора (кроме точечных
  WASM-исправлений и depth-guard резолвера) и не вводит отдельную компиляцию
  модулей, generics, GC, потоки, FFI или OOP.
- `more` остаётся самым медленным (до ~0.81 с на сценарий в этом прогоне) и
  имеет отдельный бюджет 60 с / 512 MiB; это честно отражено в лимитах.

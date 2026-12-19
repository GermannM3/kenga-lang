# Kenga Proof Obligations v0 (KV0.5/KV0.8)

Статус: **черновик KV0; артефактный формат, не интегрирован в компилятор и
CI Kenga**. Формат не привязан к конкретному proof assistant: Lean 4 выбран
первым backend проверки (ADR-001), но obligation-файл остаётся нейтральным, а
привязка к checker'у задаётся отдельным полем/адаптером.

## 1. Назначение

`kenga-po` v0 описывает:

- единицу проверки (модуль/функция, spans исходника из `kenga-ir`);
- семантику ядра (`kenga-core-v0`) и версии контракта;
- контракт (`requires`/`ensures`/loop invariants/`total`);
- список proof obligations с assumptions и целями;
- привязку к checker backend (или `pending-spike` для KV0);
- ссылку на trust manifest с перечнем доверенных компонентов и assumptions.

**Важно:** сам по себе JSON не является доказательством. Доказательство —
это сертификат/терм выбранного checker'а, проверенный независимо в соответствии
с trust manifest. В KV0 пилотные JSON — целевые обязательства для spike, а не
подтверждённые теоремы.

## 2. Каноническая схема `kenga-po` v0

Обязательные поля верхнего уровня:

| Поле | Тип | Смысл |
|---|---|---|
| `format` | string | ровно `"kenga-po"` |
| `version` | int | `0` (KV0) |
| `semantics` | string | `"kenga-core-v0"`; несовпадение с checker-адаптером — ошибка |
| `unit` | object | `{module, function, source, decl_span, body_span}`; путь `source` root-relative POSIX; spans — byte offsets как в `kenga-ir` (`line` 1-based, `start/end` 0-based `[start,end)`) |
| `params` | array | `[{name, type}]` сигнатуры функции |
| `result` | object | `{type, name:"result"}` |
| `spec_defs` | array | чистые определения, используемые в контрактах: `{name, params, return, definition, kind:"math"}`; запрещены побочные эффекты/вызовы runtime |
| `contract` | object | `{requires: string[], ensures: string[], invariants: [...], total: bool}`; `invariants` — по одной записи на цикл `{id, anchor_span?, expr}`; для v0 допустимо `anchor_span: null` с текстовым `where` |
| `assumptions` | array | `{id, statement, justification}`; для pure core — семантика `i64`/`List`, для будущих FFI — аксиомы; пустой список означает отсутствие дополнительных аксиом |
| `trust_manifest` | object | `{path, required_checker, forbid_axioms, forbid_sorry, forbid_native_ext}`; путь root-relative POSIX |
| `obligations` | array | минимум одна запись; поля ниже |
| `checker_backend` | object | `{name:"lean4", status:"pending-spike", version:null, recheck_required:true}` для KV0; после spike — версия/commit/hash |
| `metadata` | object | `{created:"YYYY-MM-DD", author_kind:"human"|"agent"|"script", notes}` |

### 2.1 Запись `obligations[]`

| Поле | Тип | Смысл |
|---|---|---|
| `id` | string | стабильный уникальный id, например `sum_list.postcondition` |
| `kind` | enum | `well_formed`, `precondition`, `postcondition`, `invariant_entry`, `invariant_preserved`, `invariant_exit`, `termination`, `no_trap` |
| `where` | string | textual anchor (например, `function body`, `while at line 6`) |
| `assumptions` | string[] | локальные гипотезы (включая предусловия/инварианты); конъюнкция |
| `goal` | string | проверяемое утверждение в математической нотации v0 |
| `goal_class` | enum | `safety`, `functional`, `termination`, `well_formedness` |
| `checker_symbol` | string/null | имя цели в checker-формализации после KV0.7; `null` до spike |
| `checked_by` | object/null | `{checker, version, certificate_path, certificate_sha256}`; `null` до реальной проверки |

Требования:

- все expressions — строки в **ограниченной математической нотации v0**
  (Int/Prop, `forall`, `exists`, `==>`, `&&`, `||`, `!`, `old()`, `result`,
  `len`, индексация, арифметика); синтаксис выражений будет заморожен после
  KV0.7;
- в `assumptions` и `goal` нельзя использовать `sorry`, `axiom`, `admit`,
  непрозрачные runtime-вызовы или ссылки на `proofs/`;
- `kind=no_trap` обязателен для каждой операции, которая может сделать trap
  (деление/остаток, индексация, `assert`) в области предусловий;
- `kind=termination` обязателен при `contract.total == true`;
- `checker_symbol` и `checked_by` заполняются только после реальной проверки;
  до этого `checked_by` обязан быть `null`, а отчёт KV0 не может называть
  обязательство доказанным.

### 2.2 Каноническая сериализация

- UTF-8 JSON, `\n` line endings, 2-space indent (или минифицированный
  канонический вид для хэширования — фиксируется в KV0.7);
- порядок ключей фиксирован схемой; массивы `obligations`/`spec_defs`
  сортируются по `id`/`name`;
- никаких абсолютных путей и временных меток внутри канонического тела
  (дата только в `metadata.created`);
- хэш obligation-файла и trust manifest записывается в verdict/certificate.

## 3. Trust manifest v0

`experiments/kv0/trust_manifest.json` (шаблон) содержит:

- `format`: `"kenga-trust-manifest"`, `version`: `0`;
- `checker`: `{name, version, commit, hash, license, recheck_required}`;
- `logic`/`semantics`: `{name:"kenga-core-v0", spec_path, hash}`;
- `frontend`: `{name, commit, trusted:true, notes}` — в KV0 frontend
  доверенный (ручной перевод/скрипт);
- `forbidden`: `["sorry","axiom","admit","native_ext","unsafe_proof"]`;
- `assumptions`: ссылки/список assumptions, включая `i64` wrap, `List`
  bounds/trap, среду исполнения (в KV0 pure core);
- `artifacts`: список файлов obligations/certificates с sha256;
- `verdict_rule`: обязательные условия для положительного verdict (все
  obligations имеют `checked_by` с прошедшим recheck, нет forbidden,
  assumptions перечислены, версии совпадают).

## 4. Негативные тесты формата/проверки (KV0.7)

Адаптер/валидатор и checker-обвязка обязаны отклонять минимум 8 мутаций:

1. `sorry`/`admit` в доказательстве или цели;
2. лишняя/скрытая `axiom` или аксиома, не перечисленная в trust manifest;
3. подменённое тело доказательства при том же `id`;
4. ослабленный `requires` (снято ограничение на переполнение/границы);
5. усиленный/изменённый `ensures` без перепроверки;
6. неверный `span`/путь исходника (несоответствие фактическому файлу);
7. несоответствие версии semantics/checker/trust manifest;
8. stale cache/повторное использование старого сертификата после изменения
   контракта или исходника;
9. пропущенное `no_trap`/`termination` obligation;
10. попытка сослаться на runtime/побочный эффект или `proofs/` в контракте.

Для каждой мутации ожидается отказ (нулевой/невалидный verdict), а не
предупреждение.

## 5. Критерии приёмки KV0.5/KV0.8

- [x] Схема и правила канонической сериализации зафиксированы (этот документ).
- [x] Есть шаблон trust manifest и 3 примерных obligation-файла для пилотов
  (`experiments/kv0/obligations/`).
- [ ] KV0.7: выбранный checker-адаптер проверяет валидные цели и отклоняет
  ≥8/10 негативных мутаций (результат фиксируется в `KENGA_KV0_REPORT.md`).
- [ ] `checker_symbol`/`checked_by` заполнены только после реального recheck.

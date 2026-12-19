# Kenga Verified Computing — Roadmap и план KV0 (2026-12-18)

Статус: **новое независимое исследовательское направление внутри Language**.
Код компилятора, существующие гейты и треки Agent/Experience и Native Kenga
Model не изменяются. Этот документ фиксирует архитектуру, границы доверия,
этапы KV0–KV4 и конкретный план KV0 без изменения компилятора.

Основание: `docs/KENGA_RATTLE_VERIFICATION_AUDIT.md` (read-only аудит Rattle
`3237c1496bb7566637d2bacf51c67d8c984d4e56` и Kenga `90636d1`).

**Статус KV0 на 2026-12-19:** KV0.1 (аудит) выполнен; KV0.2 — ADR с
Lean 4 как основным кандидатом готов, spike ещё не проводился; KV0.3–KV0.6 —
черновики (`KENGA_CONTRACTS_V0.md`, `KENGA_PROOF_OBLIGATIONS_V0.md`,
`KENGA_KV0_PILOTS.md`) и артефакты `experiments/kv0/` созданы; KV0.7/KV0.9
(реальная проверка checker'ом и итоговый отчёт) ещё впереди. Production-
компилятор не изменён.

## 1. Цель и границы

**Kenga Verified Computing (KVC)** — направление, в котором программа считается
доказанно корректной только тогда, когда независимый checker подтвердил
машинно-проверяемое доказательство её соответствия явно заданной спецификации
(контрактам) при перечисленных assumptions и зафиксированном trusted base.

KVC не означает:

- «все баги математически невозможны» без оговорки о спецификации, trust
  base и среде;
- отмену тестирования (тесты проверяют спецификацию, trusted frontend,
  окружение, сертификаты и негативные сценарии);
- переписывание Kenga под dependent types или копирование Rattle/AnTT;
- смешивание Language с Agent/Experience или Native Model.

Разделение ответственности:

| Компонент | Ответственность | Входит в soundness-core? |
|---|---|---|
| **Kenga Language** | язык, typed IR, runtime, существующие гейты | его формальная семантика — да, после утверждения |
| **Kenga Proof** | контрактный язык, обязательства, формат сертификатов, адаптер к checker'у | формат/семантика контрактов — да; AI-часть — нет |
| **Kenga Verified Compiler** | proof obligations из IR, translation validation/сертификаты проходов | проверяемые артефакты — да |
| **Внешний proof checker** | независимая проверка доказательств/сертификатов | **да, минимальный выбранный TCB** |
| **Agent / Native Model** | генерация кода/кандидатов доказательств/исправлений | **нет**, только потребители API и артефактов |

## 2. Принципы (обязательные для всех KV-этапов)

1. **Явный trust boundary.** В каждом отчёте: что доказано (исходник? IR?
   MIR? машинный код?), какие компоненты доверены (frontend, runtime,
   build/cache, checker, OS), какие assumptions.
2. **Никакого доверия к AI.** Модель может предложить доказательство, но
   принятие решения — только детерминированный checker. Ни checker, ни его
   зависимости не вызывают LLM.
3. **Никаких ослаблений существующих гейтов.** `unsupported` в WASM остаётся
   `unsupported`; новый контрактный синтаксис opt-in и не ломает legacy,
   L0–Stage 2.0 и self-host fixpoint.
4. **Маленький TCB и внешний checker.** Не писать свой proof assistant с нуля;
   выбрать существующее ядро после сравнительного spike; фиксировать версию,
   лицензию и hash артефактов checker'а.
5. **Сначала семантика и структурированный IR, потом «verified backend».**
   Нельзя доказывать сохранение семантики token edits/декларационного
   footprint'а; нужен structured typed IR/CFG и memory model (Stage 2/3).
6. **Машинная проверка в CI.** Proof obligations/сертификаты — канонические
   файлы, проверяемые отдельным job'ом; негативные мутации должны падать.
7. **Честные claims.** В документации разрешены только формулировки вида
   «доказано свойство P для артефакта A относительно семантики S при
   assumptions T и trusted base B». Слова «баги невозможны» без этого — запрещены.
8. **Лицензионная чистота.** Любое заимствование кода/библиотек — только после
   per-folder/per-dependency аудита лицензий и NOTICE.

## 3. Целевая архитектура (ориентир, не реализация KV0)

```
Kenga source (+ opt-in contracts)
        │  frontend (на первом этапе TRUSTED)
        ▼
structured typed IR  ──►  Kenga Proof obligations (канонический JSON/term)
        │                              │
        │                              ▼
        │                    внешний proof checker (независимый)
        │                              │
        │                              ▼
        │                    proof certificate / verdict + trust manifest
        ▼
reference IR semantics / interpreter
        │  translation validation / сертификаты проходов
        ▼
backend (сначала один target; затем остальные по одному)
        │
        ▼
исполняемый артефакт + assumptions
```

До появления structured IR и memory model (Stage 2/3) допустимы только
исследовательские артефакты KV0: документы, пилотные спецификации, прототипы
proof obligations/адаптера **вне production-компилятора**.

## 4. План KV0 — Audit + Formal Specification Pilot

**Цель KV0:** подготовить и проверить фундамент, не меняя существующий
компилятор: выбрать логику/checker, зафиксировать минимальный контрактный
язык и trust boundary, написать 3 пилотные спецификации и прототип
машинной проверки obligation'ов/сертификатов для чистого ядра.

**Бюджет/ограничения:** только docs + отдельные прототипы/артефакты вне
`bootstrap/` и `kenga/`; никаких изменений синтаксиса Kenga в компиляторе;
существующие гейты остаются зелёными без изменений.

### 4.1 Задачи KV0

| ID | Задача | Результат | Критерий приёмки |
|---|---|---|---|
| KV0.1 | Аудит Rattle/Kenga (выполнено) | `docs/KENGA_RATTLE_VERIFICATION_AUDIT.md` | зафиксированы trust base, ограничения, лицензии, выводы |
| KV0.2 | Сравнение proof checker'ов | `docs/KENGA_PROOF_CHECKER_ADR.md` | матрица AnTT/Lean 4/Rocq/F*: TCB, лицензия, kernel size, offline/determinism, Windows/Linux CI, serialization, поддержка fixed-width integers/arrays/maps, стоимость; выбор + fallback |
| KV0.3 | Formal semantics boundary v0 | раздел в `docs/KENGA_CONTRACTS_V0.md` | формально описаны типы/выражения/утверждения чистого ядра, `old`/`new`/`result`, partial/total, запрет побочных эффектов в контрактах |
| KV0.4 | Draft контрактного синтаксиса (без реализации) | `docs/KENGA_CONTRACTS_V0.md` | opt-in, не ломает legacy/L2/OOP-A/Stage2; контракт — свойство функции/цикла; явные assumptions/аксиомы запрещены по умолчанию |
| KV0.5 | Proof obligation format v0 | `docs/KENGA_PROOF_OBLIGATIONS_V0.md` | канонический JSON/term, ссылки на spans Stage 1, версия семантики, assumptions, expected type; детерминированная сериализация |
| KV0.6 | 3 пилотные функции + спецификации | `docs/KENGA_KV0_PILOTS.md` | для каждой: математическая спецификация, контракт, ожидаемые proof obligations, ссылка на существующий Kenga-код/псевдокод, тестовые входы/граничные случаи |
| KV0.7 | Prototype checker adapter + негативные тесты | отдельная папка/скрипт вне production-компилятора (например, `experiments/kv0/`) | checker принимает валидный кандидат и отклоняет ≥8 мутаций: подделанное доказательство, ослабленный/подменённый контракт, неверный span/тип, лишняя аксиома, stale cache |
| KV0.8 | Trust manifest + verdict template | раздел в `docs/KENGA_PROOF_OBLIGATIONS_V0.md` | перечислены версии checker/логики/frontend/build, assumptions, axioms, список доказанных единиц; без этого вердикт недействителен |
| KV0.9 | Итоговый KV0-отчёт и решение go/no-go | `docs/KENGA_KV0_REPORT.md` + ADR | вывод: какой checker выбран, какие свойства реально проверяемы, оценка KV1, риски; явное решение о переходе к KV1 |

### 4.2 Пилотные функции для KV0

Все три — чистые функции на существующих типах Kenga (`i64`,
`List<i64>`), без новых возможностей языка; контракты пишутся в драфтовом
контрактном синтаксисе и переводятся в выбранный checker вручную/скриптом.

1. **`sum_list(xs: List<i64>) -> i64`**
   - предусловие: ограничение длины/суммы (например, `0 <= len(xs) <= 1000`,
     `forall i, |xs[i]| <= 10^12`, сумма не переполняет `i64`);
   - постусловие: `result == Σ_{i=0}^{len-1} xs[i]`;
   - проверяет: инвариант цикла, `len`/индексация, арифметика с границами.
2. **`find_index(xs: List<i64>, key: i64) -> i64`**
   - постусловие: `result == -1 → ∀ i < len(xs): xs[i] != key`;
     `0 <= result < len(xs) → xs[result] == key`;
   - проверяет: кванторы/поиск, ветвления, ранний `return`, границы массива.
3. **`reverse_list(xs: List<i64>) -> List<i64>`**
   - постусловие: `len(result) == len(xs)` и
     `∀ i < len(xs): result[i] == xs[len(xs)-1-i]`;
   - проверяет: две коллекции/индексация, инвариант двух указателей; более
     простой шаг к будущему round-trip (`decode(encode(x)) == x`) для
     архиватора/сериализации.

Для каждой функции в `KENGA_KV0_PILOTS.md` фиксируются:

- формальная математическая спецификация (включая область определения);
- draft-контракт `requires`/`ensures` (концептуально, без включения в
  компилятор);
- список proof obligations: предусловие вызывающего, постусловие, инвариант
  цикла, вариант/termination (если `total`), границы/переполнения;
- ожидаемые assumptions (семантика `i64`, памяти/списка, runtime);
- минимум 5 тестовых/граничных кейсов (пустой список, один элемент,
  экстремальные значения, отсутствие ключа, переполнение/ошибка
  предусловия).

### 4.3 Выбор proof checker (KV0.2)

Не фиксировать выбор заранее; провести короткий spike (1–2 дня) по критериям:

- размер и зрелость kernel; наличие независимого rechecker'а;
- лицензия и возможность offline/CI использования без облака;
- выразимость fixed-width `i64`/битовых операций, списков/массивов,
  индукции/кванторов, later — памяти;
- детерминизм/контроль кэшей (у Rattle stale caches — известная дыра);
- наличие сериализации proof terms и API для внешнего checker'а;
- Windows/Linux сборка и время проверки в CI.

Предварительный shortlist: **Lean 4** (экосистема/арифметика/bitvectors),
**Rocq** (малый kernel), **F*** (SMT-автоматизация, но больше TCB), **AnTT**
(референс Rattle, но research preview/not maintained/known holes). Решение и
обоснование — в ADR. Собственный proof assistant не разрабатывается.

### 4.4 Границы KV0 (что НЕ делаем)

- не меняем `bootstrap/kenga_l2.c`, `kenga/**`, CLI, гейты и CI-требования
  Stage 1/2.0;
- не добавляем `requires`/`ensures` в парсер Kenga;
- не доказываем backend/CPU/ОС;
- не заявляем verified build или verified executable;
- не смешиваем KVC-артефакты с Agent/Experience/Native Model.

### 4.5 Критерии выхода KV0

- [ ] Аудит и ADR checker'а приняты; выбранный checker зафиксирован по версии/hash.
- [ ] `KENGA_CONTRACTS_V0.md`, `KENGA_PROOF_OBLIGATIONS_V0.md`,
  `KENGA_KV0_PILOTS.md`, `KENGA_KV0_REPORT.md` готовы.
- [ ] Для 3 пилотных функций сгенерированы proof obligations в v0-формате и
  проверены выбранным checker'ом (валидные проходят, ≥8 негативных мутаций
  отклоняются).
- [ ] Trust manifest/verdict template зафиксирован; assumptions перечислены.
- [ ] Существующие гейты Kenga и self-host fixpoint не изменились и зелёные;
  production-компилятор не изменён.
- [ ] Принято явное решение go/no-go по KV1.

## 5. Дальнейшие этапы KV1–KV4 (после KV0)

### KV1 — Proof Engine Integration

- **Зависимости:** structured typed IR (следующий срез Stage 1/2) и
  утверждённый KV0 ADR; для memory-свойств — Stage 3.
- **Работы:** адаптер к выбранному checker'у; канонический proof obligation
  emitter из typed IR (для начала — декларации/контракты/чистые функции);
  формат сертификатов; trust manifest; отдельный CI job `kv1-proof`;
  негативные тесты (tampered proof/contract/span/axiom/stale cache).
- **Выход:** checker в CI проверяет реальные obligations из Kenga IR;
  доказательства нельзя обойти `unproved`/axiom без явной записи в verdict;
  production-семантика языка не изменена; все старые гейты зелёные.

### KV2 — Verified Functions

- **Зависимости:** KV1; минимум structured expression IR + memory model для
  выбранного core-подмножества (Stage 2/3).
- **Работы:** формальная семантика чистого core-подмножества (fixed-width
  `i64`/`f64` с явными правилами, `bool`, структуры, `List<T>`/`Map<K,V>`),
  reference interpreter для семантики, machine-checked контракты для
  небольших функций (арифметика, поиск, сортировка, строки/массивы,
  сериализация).
- **Выход:** ≥10 верифицированных функций, доказательства приняты checker'ом;
  semantic parity reference interpreter против существующих 4 сред; новые
  тесты не используют `dyn`-обходы; доказательства/сертификаты в CI;
  L0–Stage2/selfhost без регрессий.

### KV3 — Verified IR / Translation Validation

- **Зависимости:** KV2, Stage 3 memory model, structured IR с формальной
  семантикой и явными правилами lowering.
- **Работы:** proof obligations для проходов/оптимизаций; translation
  validation (сертификат на каждый проход/backend) и/или доказанные правила
  преобразований; начать с одного target (reference bytecode VM или
  WASM-подмножество), не со всех четырёх и не с native x86.
- **Выход:** для выбранного target каждая стадия lowering выдаёт проверяемый
  сертификат; semantics preservation проверяется машинно; trust boundary
  (frontend/backend/build) зафиксирован; остальные backend'ы явно помечены
  `unverified` до своих сертификатов.

### KV4 — Verified Executables (один профиль)

- **Зависимости:** KV3 + выбранная платформенная модель/assumptions (не
  обязательно полная модель x86/Linux на старте; можно ограниченный
  WASM/VM-профиль или документированный native-профиль с runtime).
- **Работы:** end-to-end theorem/сертификат для одного executable-профиля:
  source/IR contracts → compiled artifact; явные assumptions об ОС/CPU/FFI;
  воспроизводимая сборка; verdict/trust manifest в артефакте.
- **Выход:** один честно заявленный end-to-end verified профиль с
  опубликованным TCB и assumptions; документально запрещены claims вне
  профиля; FFI-аксиомы и `unsupported` явны; тесты проверяют spec/frontend/
  environment и негативные сценарии.

## 6. Влияние на текущую дорожную карту Kenga

KVC — **параллельный исследовательский трек**, не замена Stage 2.1/3/4:

- **Stage 2.1 (generic struct/fn/impl, traits, Option/Result)** остаётся
  критическим путём: без него язык не решает прикладные задачи, а generic
  semantics понадобится KV2/KV3.
- **Stage 3 (memory model/runtime/capabilities)** — обязательное предусловие
  для KV3/KV4: без формально описанной памяти/владения нельзя верифицировать
  backend.
- **Stage 4 (toolchain/real applications)** не блокируется KVC; наоборот,
  toolchain даст CI для proof artifacts.
- **KV0** выполняется сейчас как docs/spike и не меняет компилятор.
- **Agent/Experience и Native Model** остаются отдельными треками. После KV0
  для них можно определить только интерфейсы: `proof_obligations` /
  `proof_certificate` / `verdict` как внешние контракты; их реализация и
  доверие к ним не входят в soundness-core.

## 7. Риски и меры

| Риск | Мера |
|---|---|
| Ошибка в спецификации/контракте | ревью спецификаций, тесты/контрпримеры, явные assumptions, пилоты с граничными случаями |
| Ошибка/дыра в checker'е или кэше | выбор зрелого kernel, фиксация версии/hash, offline/no-cache режим, негативные тесты, recheck |
| AI генерирует ложное/неполное доказательство | checker не доверяет AI; запрет `unproved`/скрытых аксиом; вердикт с trust manifest |
| Разрастание TCB | внешний checker, малый core, без своей теории типов; каждый компонент — с обоснованием |
| 4 backend'а расходятся | один reference core/target для KV3, translation validation, остальные честно `unverified` |
| Остановка продукта ради верификации | KVC параллелен Stage 2/3/4; KV0 без изменений компилятора; go/no-go после KV0 |
| Лицензионное загрязнение | per-folder/per-dependency аудит, NOTICE, не вендорить Rattle/AnTT без решения |
| Красивые, но пустые claims | шаблон claim'а: свойство + артефакт + семантика + assumptions + trusted base; запрет «все баги невозможны» |
| Дорогие proof obligations/интерактивность | начать с малых чистых функций, автоматизировать рутину, измерять время checker'а в CI |

## 8. Ближайшие действия

1. Принять/отклонить выбор внешнего checker'а после spike KV0.2.
2. Заполнить `docs/KENGA_CONTRACTS_V0.md`, `docs/KENGA_PROOF_OBLIGATIONS_V0.md`,
   `docs/KENGA_KV0_PILOTS.md`.
3. Сделать прототип KV0.7 в `experiments/kv0/` (вне production-компилятора)
   с ≥8 негативными тестами.
4. Сформировать `docs/KENGA_KV0_REPORT.md` и go/no-go по KV1.
5. Параллельно продолжать Language-этапы (Stage 2.1 и далее), не смешивая
   их с Agent/Native Model.

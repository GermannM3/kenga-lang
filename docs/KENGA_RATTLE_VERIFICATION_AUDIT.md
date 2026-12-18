# Kenga × Rattle — аудит верификации (2026-12-18)

Статус: **read-only архитектурный аудит** для нового направления **Kenga Verified
Computing**. Код Kenga и компилятор не изменялись. Документ не является
независимой проверкой доказательств Rattle.

- Kenga: `main` = `90636d1` (Stage 2.0 typed collections, все Language-гейты
  зелёные).
- Rattle: `anthropics/rattle`, `main` = `3237c1496bb7566637d2bacf51c67d8c984d4e56`
  (research preview; проверялись README, `THREAT_MODEL*.md`, `logic/`,
  `compiler/proving/`, `compiler/backend/refinement/`, `antt/`,
  `x86-model/`, `skills/`, примеры zlib/ray tracer, `NOTICE`/лицензии).
- Метод: чтение документации и структуры репозитория, git tree/files. Полная
  сборка Rattle (4–6 ч, 32 GiB RAM, ~100 GB диска) и независимый recheck
  доказательств не выполнялись.

## 1. Что Rattle реально построил

Rattle — не «язык с `requires/ensures`», а связка из трёх подсистем:

| Компонент | Что делает | Где граница доверия |
|---|---|---|
| **Rattle** | Rust-подобный язык, MIR, контракты, proof obligations, backend | frontend source→MIR **доверенный**; surface language не имеет полной формальной семантики |
| **AnTT** | proof assistant/зависимая теория (Cartesian cubical type theory), малый kernel + elaborator + кэши | kernel/elaborator/cache считаются доверенными; kernel/elaborator новы и не вычитаны построчно |
| **x86-model** | формальная модель x86-64 и Linux (Lean + AnTT), исполняемая модель, verified demo compiler | соответствие реальному CPU/ядру **тестируется, но не доказано**; у модели есть известные пропуски/редкие исполнения |

Цепочка утверждения Rattle:

```
Rattle source (contracts)
        │  frontend: trusted (может молча miscompile; proof описывает получившийся MIR)
        ▼
       MIR  ── formal semantics + contracts → proof obligations
        │  AnTT checker (не доверяет proof generator/borrow checker)
        ▼
   proof checks
        │  backend refinement theorem IsCompiledFrom (для программ без FFI)
        ▼
x86-64 Linux executable  ── работает на модели x86/Linux
```

Ключевые честные ограничения из собственного `THREAT_MODEL.md`:

- доказательства относятся к **MIR**, а не к исходному тексту; ошибка
  frontend'а или чтения контракта означает, что проверяется не та программа;
- verification гарантирует (при корректной trusted base) отсутствие UB,
  выполнение контракта `main`, termination для `#[total]`, но **не** обещает
  прогресс/время/память/отсутствие side channels;
- stack/heap overflow допускается теоремой backend'а: программа, падающая
  сразу, формально удовлетворяет любому контракту;
- syscall contract описывает вызовы, а не итоговое состояние диска;
- foreign functions превращаются в аксиомы: одна ложная аксиома уничтожает
  все гарантии;
- известные holes: stale AnTT caches, custom axioms, редактирование файлов во
  время сборки, misleading contracts, непроверенные библиотеки, баги frontend'а;
- `rattle` executable сам не верифицирован (линкует непроверенный AnTT/musl,
  bootstrap-сборка); для важных теорем предлагается recheck через AnTT;
- поддержан только x86-64 Linux, сборка тяжёлая (Bazel, Rust nightly, десятки
  GiB RAM/диска), репозиторий — research preview, not maintained, not
  accepting contributions, не security-audited, не для production/untrusted.

## 2. Что именно проверяется и чем это подкреплено

- Контракты `requires`/`ensures` пишутся на AnTT; функции помечаются `#[total]`
  при необходимости. Компилятор строит proof obligations по MIR; рутинные
  обязанности закрывает borrow checker/генератор доказательств, остальные —
  тактики/ручные доказательства. **Borrow checker и proof generator не входят
  в trusted base**, потому что их вывод проверяет AnTT.
- Backend имеет теорему `IsCompiledFrom`: исполнение собранного executable
  соответствует fair-исполнению MIR (с учётом syscalls, exceptions вроде
  stack overflow, signals и assumptions о среде).
- Масштаб демонстраций (по заявлениям авторов, preliminary):
  - verified zlib: ~500-строчная спецификация, три реализации (включая
    inline AVX-512), round-trip и decompression contracts; заявленный
    benchmark ~1.5× быстрее libdeflate — **предварительный, не независимый**;
  - verified ray tracer (физика → FP/SIMD/threads) и компилятор;
  - x86/Linux model: загрузка Linux, запуск GCC/Python/Java/Doom и т.п.;
  - bootstrap: компилятор написан на Rattle, собирается через AnTT, затем
    self-host; две O3-сборки сверяются побайтно; финальный `rattle` всё равно
    не верифицирован.
- Вывод: это **сильная инженерная заявка на end-to-end verified compilation**
  в узком профиле (x86-64 Linux, Bazel, крупный TCB из AnTT, модели и
  bootstrap), а не «все баги исчезли». Формулировка «математически исключает
  все ошибки» не соответствует даже их threat model: доказывается
  соответствие контрактам при явных assumptions и доверии к TCB/frontend.

## 3. AI-workflow в Rattle

В репозитории есть `AGENTS.md`/`CLAUDE.md` и два Agent-скилла:

- `skills/rattle/SKILL.md` — цикл: написать спецификацию/код/контракты,
  запустить `.dev`-проверку, читать открытые goals, усиливать инварианты или
  добавлять леммы, не ослаблять контракт и не добавлять `unproved/axioms`
  ради зелёного результата; для интерактивного цикла — много итераций;
- `skills/antt/SKILL.md` — синтаксис/тактики AnTT, работа с целями и
  библиотеками.

Показательно, что:

- AI-агенты используются как **авторы кода и доказательств и как red-team**
  (в threat model упомянуты атаки/аудит агентами);
- финальное слово всегда за независимым checker'ом (AnTT), а не за моделью;
- при этом авторы прямо фиксируют, что агентский аудит нашёл десятки багов во
  frontend/contracts/foreign-code, а кэши/аксиомы остаются источником
  ложных доказательств.

Урок для Kenga: AI-разработчик должен быть **вне** soundness-ядра. Модель
генерирует код, контракт и кандидат доказательства; отдельный checker и
детерминированный CI принимают или отклоняют сертификат.

## 4. Лицензии и переиспользование

- Корень репозитория и `antt/`: **Apache-2.0** (`LICENSE`, `antt/LICENSE`);
  `NOTICE` перечисляет сторонние компоненты и указывает на `rattle/NOTICE`,
  `antt/NOTICE.md`, `antt/mathlib/NOTICE.md`, `x86-model/x86/NOTICE`,
  `x86-model/x86-user/NOTICE`, `x86-model/x86-run/NOTICE` и лицензии в
  `third_party`-каталогах (Mathlib, Cubical, Lean, Intel XED, Cephes, Linux,
  SplitMix64 и др.).
- Apache-2.0 позволяет изучение/переиспользование с соблюдением условий
  (copyright/NOTICE/изменения), но **не отменяет** лицензии портированных
  каталогов и зависимостей. Перед любым копированием кода/библиотек нужен
  отдельный per-folder/per-dependency license inventory.
- Архитектурные идеи (контракты, разделение trusted boundary, translation
  validation, независимый checker) можно изучать и реализовывать
  самостоятельно, не копируя код. Вендорить `antt/` или `x86-model/` в Kenga
  без отдельного решения и лицензионного аудита не следует.

## 5. Аудит Kenga: где мы сейчас

### 5.1 Что уже есть

- Собственный язык, модульная система, OOP-A struct/impl/methods, typed
  collections `List<T>`/`Map<K,V>`, self-host компилятор/VM и 4 среды:
  WASM, lite, more, native.
- Автоматические conformance-гейты (все зелёные на `90636d1`):
  - L0: 10/10 программ + 7/7 CLI/files/loopback HTTP сценариев;
  - L1: 71/71 required (+1 optional WASM unsupported);
  - L2.0: 116/116 required;
  - L2.1: 128/128 required;
  - L2.2: 70/70 required (+18 optional WASM unsupported, не pass);
  - OOP-A: 124/124 required;
  - Stage 2.0 typed collections: 114/114 required (+2 optional WASM
    unsupported, не pass);
  - self-host fixpoint `gen0.c == gen2.c`, 480599 байт; wasm-smoke.
- Stage 1 typed IR baseline (`kenga-ir` schema 1): декларации модулей,
  импортов, структур с flat-leaf layout, функций, методов, capability
  annotations, байтовые spans и typed expression footprints; legacy fallback.
- `bootstrap/kenga_l2.c`: 111 989 байт / ~2983 строк; `bootstrap/kenga_lite.c`:
  19 481 байт / 513 строк; `kenga/compiler/more.kenga`: 175 505 байт;
  `lower_c`/`lower_kv`/`wasm`: 77 115 / 104 147 / 100 575 байт; 34
  generated `.inc.c` суммарно ~411 KiB.

### 5.2 Чего нет и что блокирует верификацию

1. **Нет формальной семантики языка или IR.** Stage 1 IR — это
   декларации + footprint выражений, а не структурированный AST/CFG/SSA с
   формальными правилами вычисления. Доказывать нечего, пока нет семантики
   ядра и структурированного IR.
2. **Frontend остаётся trusted.** Как и у Rattle, перевод исходника/токенов в
   IR и token edits в backend доверенный; без явной границы любые
   доказательства относятся только к IR, а не к исходнику.
3. **Нет единого формального memory/runtime model.** lite/more/lower_c/
   lower_kv/WASM имеют разные модели памяти/кучи (C heap/realloc, KVal,
   bump-арена WASM); OOP-A value semantics реализована генерацией копирующих
   helper'ов; формально это не описано.
4. **Четыре backend'а и дублирующие резолверы.** В `kenga/**/*.kenga` четыре
   определения `resolve_imports`; backend entrypoints независимы. Полная
   верификация всех четырёх — не первый шаг; нужен один формальный core и
   постепенная translation validation.
5. **Нет proof checker/контрактного языка/формата сертификатов.** Gate'ы
   проверяют поведение и размеры, но не свойства «для всех входов».
6. **Многие практические фичи ещё впереди:** generic struct/fn/impl, traits,
   `Option`/`Result`, structured AST/IR, capability/runtime/FFI/toolchain.
   Ставить всё это на паузу ради верификации рано: без них язык не решает
   прикладные задачи, а без structured IR невозможен серьёзный KV3.

### 5.3 Что даёт нам Kenga по сравнению с Rattle

- 4 среды исполнения и честный `unsupported` (WASM) — больше покрытие
  платформ, чем у Rattle (x86-64 Linux only).
- Уже есть воспроизводимые conformance-гейты, golden-тесты, self-host
  fixpoint и дисциплина «unsupported never pass».
- Меньше и проще ядро: полезно для малого trusted core и быстрого внедрения
  контрактов на выбранном подмножестве.
- Компенсирующие ограничения: нет зависимых типов, verified backend,
  формальной модели CPU/OS и многолетней экспертизы proof assistant'ов.

## 6. Что брать у Rattle, а что не копировать

**Брать (как принципы/архитектурные образцы):**

- контракты как отдельный слой, а не сахар компилятора;
- явная граница «что доказано» (MIR/IR) vs «что доверено» (frontend,
  runtime, build, OS);
- независимый маленький checker, который не доверяет ни AI, ни генератору
  доказательств;
- proof obligations как машинно-читаемые артефакты + детерминированная
  проверка в CI + негативные тесты на подделанные доказательства/кэши;
- trust manifest/verdict с аксиомами и assumptions в каждом отчёте;
- честные ограничения (ресурсы, environment, FFI, side channels) и запрет
  формулировок «все баги невозможны».

**Не копировать/не начинать сейчас:**

- собственный proof assistant и cubical type theory (AnTT — отдельный
  многолетний проект; для Kenga разумнее внешний kernel/checker);
- формальную модель x86/Linux и verified O3 backend (огромный TCB/ресурсы;
  начинать с reference core/translation validation/одного target);
- Rust-подобный синтаксис и Bazel-монорепо Rattle как обязательную основу;
- зависимые типы, `dyn`-доказательства и FFI-аксиомы до того, как есть
  structured IR, memory model и базовые generic/traits;
- «cargo cult» доказательств: без формальной спецификации и checker'а это
  только документация.

## 7. Вывод аудита

Rattle подтверждает, что end-to-end verification для системного языка
возможна, но цена — большой TCB, тяжёлая инженерия доказательств, узкий
профиль платформы и явные допущения. Для Kenga правильный ответ — не
догонять Rattle по dependent types/модели x86, а:

1. сохранить текущий темп Language-срезов (Stage 2.1 generics/traits,
   structured IR, Stage 3 memory/runtime, Stage 4 toolchain);
2. выделить **Kenga Verified Computing** как независимое исследовательское
   направление внутри Language с собственными гейтами и бюджетом;
3. начать с **KV0: аудит + выбор внешнего checker + минимальный контрактный
   язык + 3 пилотные спецификации/обязательства без изменения компилятора**;
4. строить формальную семантику и верификацию **поверх structured typed IR и
   memory model**, а не поверх token edits или текущего declaration-only IR.

Детальный план KV0–KV4 и критерии выхода — в
`docs/KENGA_VERIFIED_COMPUTING_ROADMAP.md`.

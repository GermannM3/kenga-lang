# Kenga Agent Runtime (Stage 3)

`examples/agent_runtime.kenga` — первый полноценный агентский рантайм на Kenga.
Один и тот же исходник без изменений исполняется в **WASM**, **native lite**
(`run --lite` / standalone) и **more-VM** (`run` в клоне) и печатает побайтово
одинаковый структурированный результат (после нормализации CRLF).

```bash
# WASM (без C-компилятора и C-рантайма)
bootstrap\bin\kenga-lite.exe emit-wasm examples\agent_runtime.kenga -o agent_runtime.hex
node scripts\wasm-run.mjs agent_runtime.hex

# native lite
bootstrap\bin\kenga-lite.exe run --lite examples\agent_runtime.kenga

# more-VM (default в клоне)
bootstrap\bin\kenga-lite.exe run examples\agent_runtime.kenga
```

Логика принятия решений, память, состояния, реестр инструментов и формирование
ответа написаны на Kenga. Сеть, файловая система и реальные вызовы моделей не
эмулируются внутри WASM: внешние возможности подключаются через единый
**Host Capability Interface**.

## Архитектура

```
KENGA AGENT (agent_runtime.kenga, pure Kenga)
├── Agent Core        agent_step_json: JSON request -> context -> plan ->
│                     tools -> memory update -> structured JSON response
├── Memory Engine     agent_initial_state + versioned snapshot (memory_version=1):
│                     facts map, bounded history, context snapshot, counters
├── State Engine      state_next / apply_transition / transition_error:
│                     explicit states, events, traces, error/limit states
├── Tool Runtime      tool_registry_json / tool_registry_allows:
│                     local tools calc, neural.score, remember, memory.read;
│                     deterministic tool_events with call_id/args/ok/result
├── Host Capability   host_invoke(host_obj, capability, args):
│   Interface         model.infer, clock.now from deterministic request.host
│                     fixture; a real host adapter can bind the same interface
│                     to files / network / models (not implemented in WASM)
└── Neural Core       tool_neural_score: local pure-Kenga fixed-point ReLU MLP
                      (2 inputs -> 2 hidden -> 1 output), integer arithmetic;
                      runs deterministically in WASM/lite/more-VM without f64
                      formatting or an external runtime
```

Все функции находятся в `examples/agent_runtime.kenga` (без импортов и без C-кода
внутри агента).

## Формат памяти (версия 1)

Снимок памяти — обычный JSON-объект; `memory_version = 1`.

| Поле | Назначение |
|---|---|
| `memory_version` | версия формата памяти (`1`; другая версия → `unsupported_memory_version`) |
| `agent` | имя агента (`kenga-agent-runtime`) |
| `config` | лимиты: `max_steps`, `max_tool_calls`, `max_facts`, `max_history` |
| `counters` | `steps`, `tool_calls` (бюджет текущего запроса), `requests` (всего запросов) |
| `state` | текущее состояние State Engine (`init`/`done`/`limit_exceeded`/… ) |
| `facts` | долговременная память: map «ключ → значение» |
| `history` | ограниченная история запросов: массив записей (request_id, intent, state, answer, tool_calls, trace) |
| `last_request_id`, `last_intent`, `last_answer` | кратковременный контекст последнего запроса |

Память сохраняется как JSON-снимок (`json_encode(resp.memory)`), а после
перезапуска восстанавливается только из этого снимка (`agent_step_json(snap1, req2)`):
никаких глобальных переменных между вызовами нет. В WASM файлового I/O нет,
поэтому снимок можно передать хосту/положить в файл на стороне хоста или
использовать как транспорт между запусками.

## State Engine

Явные состояния и переходы (`state_next(cur, event)`):

| Событие | Из состояния | В состояние |
|---|---|---|
| `request` | `init` / `done` | `loading_context` |
| `context_loaded` | `loading_context` | `planning` |
| `plan_ready` | `planning` | `calling_tool` |
| `tool_done` | `calling_tool` | `observing` |
| `next_step` | `observing` | `planning` |
| `plan_finished` | `planning` | `updating_memory` |
| `memory_updated` | `updating_memory` | `done` |
| `fail` | любое | `error` |
| `limit` | любое | `limit_exceeded` |

Каждый переход увеличивает `counters.steps` и проверяется лимитом `max_steps`;
при превышении состояние становится `limit_exceeded`, ошибка —
`limit_steps_exceeded`. Полная трасса переходов возвращается в `state_trace` и
сохраняется в записи истории.

## Tool Runtime и Host Capability Interface

Реестр инструментов — JSON (`tool_registry_json`): имя, вид (`local`/`host`),
описание. Перед вызовом план проверяется через `tool_registry_allows`; неизвестный
инструмент даёт детерминированную ошибку `unknown_tool`.

Локальные инструменты (реализованы на Kenga):

- `calc` — детерминированный расчёт `(a + b) * mul`;
- `neural.score` — Neural Core: локальная фиксированно-точечная ReLU-сеть
  (2 входа `a,b` → 2 скрытых `h1,h2` → 1 выход `score`, только `i64`-арифметика),
  результат `{model:"mlp-relu-2x2x1", a, b, h1, h2, score, label}`;
- `remember` — запись факта в `facts` с проверкой лимита `max_facts`
  (`limit_facts_exceeded` при переполнении);
- `memory.read` — чтение факта из `facts` (`found`/`value`).

Внешние возможности:

- `model.infer` — structured model response (label/summary/…);
- `clock.now` — детерминированное время из fixture.

Оба вызываются через `host_invoke(host_obj, capability, args)`. В демо
`request.host` содержит детерминированные ответы для capability; при отсутствии
ответа возвращается `capability_unavailable`. В реальном развёртывании тот же
интерфейс реализуется хост-адаптером (файлы, сеть, модель) вне WASM, при этом
исходник `agent_runtime.kenga` не меняется.

## Neural Core

`tool_neural_score(args)` — маленькая нейросеть, целиком написанная на Kenga
внутри `agent_runtime.kenga`:

```
h1 = relu(a * 6 + b * 3)
h2 = relu(a * 2 + b * 5)
score = relu(h1 * 4 + h2 * 2)
label = "positive" if score >= 100 else "low"
```

Для `a = 7, b = 5` получаются `h1 = 57`, `h2 = 39`, `score = 306`,
`label = "positive"`. Веса фиксированные, вычисления целочисленные (`i64`),
поэтому результат детерминирован и побайтово одинаков в WASM, lite и more-VM;
сеть не требует внешнего рантайма, f64-форматирования или C-кода. `model.infer`
остаётся отдельной внешней capability: её ответ в демо приходит из fixture
`request.host`, а в реальном хосте может быть настоящей моделью.

## Пять обязательных требований

1. **Детерминизм.** Нет `now_ms`, случайности и обращений к окружению; ответы
   хоста задаются в запросе. В `main` проверяется `agent_step_json(state0, req1)`
   повторно → строка ответа совпадает побайтово (`assert(replay_json == resp1_json)`).
2. **Версионирование памяти.** `memory_version = 1`; снимок с версией `99`
   возвращает `unsupported_memory_version`.
3. **Восстановление после перезапуска.** `resp2` считается свежим вызовом
   `agent_step_json(snap1, request2)`, где `snap1` — только JSON-снимок памяти
   после `req1`. В `resp2` загружены `facts.last_compute = 24`, история выросла
   до 2 записей, `requests = 2`, `context.state_before = "done"`.
4. **Лимиты.** `max_steps`, `max_tool_calls`, `max_facts`, `max_history`
   проверяются в рантайме; в `main` отдельно проверяются сценарии:
   `limit_steps_exceeded`, `limit_tool_calls_exceeded`, `limit_facts_exceeded`.
   `steps`/`tool_calls` — бюджеты текущего запроса, `facts` — общий объём
   долговременной памяти, `history` обрезается до `max_history`.
5. **Тройной parity.** `scripts/wasm-smoke.sh/.cmd` сравнивают вывод
   `agent_runtime.kenga` в WASM, native lite и more-VM; вывод побайтово одинаков
   (CRLF нормализуется).

## Сценарий демо

1. **Req-1 (`compute`)**: холодный старт → загрузка контекста (пустые facts,
   история 0) → план `model.infer, calc, neural.score, remember, clock.now` →
   `calc` считает `(7+5)*2 = 24` → `neural.score` даёт `306 (positive)` на
   входах `a=7, b=5` → `remember` сохраняет `last_compute=24` → `clock.now` даёт
   `2026-12-16T00:00:00Z` → ответ
   `computed 24; neural 306 (positive); model confirmed compute intent; saved last_compute=24 at 2026-12-16T00:00:00Z`,
   снимок памяти с историей, фактом и счётчиками (`steps=19`, `tool_calls=5`).
2. **Req-2 (`recall`)**: только `snap1` + новый JSON-запрос → fresh-запуск
   загружает `last_compute=24` из истории/facts → план `memory.read, model.infer,
   remember` → читает факт, сохраняет `last_recall=24`, отвечает
   `recalled last_compute=24; ...`; `requests=2`, `history` — 2 записи,
   `tool_calls=3` (бюджет текущего запроса).
3. **Лимиты/версия**: три стресс-сценария (`max_tool_calls=1`, `max_facts=0`,
   `max_steps=3`) и снимок `memory_version=99`; все дают детерминированные
   `limit_*_exceeded` / `unsupported_memory_version`.
4. **Replay**: повторный `req1` с тем же начальным снимком даёт идентичный JSON.

## Ограничения (честно)

- Хост-возможности в демо — детерминированные fixture-ответы из
  `request.host`; реальные сеть/файлы/модели в WASM не реализованы. Это
  архитектурный интерфейс, а не встроенный сетевой/файловый рантайм.
- Neural Core в этом срезе — намеренно маленькая фиксированно-точечная ReLU-сеть
  (2→2→1, `i64`-веса) внутри `tool_neural_score`; это реальный локальный MLP, но
  не обученная большая модель и не GPU/transformer. `model.infer` в демо —
  внешняя capability из fixture `request.host`; хост-адаптер может заменить её
  настоящей моделью без изменения Agent Core.
- Планировщик детерминированный и табличный (`compute`/`recall`); это не LLM-
  планировщик. Состояния и переходы фиксированы в `state_next`.
- WASM bump-аллокатор: с Stage 4 memory 256 страниц = **16 MiB** (heap от 65536),
  GC/free нет; запас памяти поднят с 1 MiB (Stage 1–2) → 4 MiB (Stage 3) →
  16 MiB, чтобы полный 5-seed `living_agent.kenga` с валидацией снимков
  укладывался без OOB. В lite/more ограничений по 16 MiB нет.
- `struct` в `agent_runtime` не используется: состояние и сообщения — JSON/map,
  чтобы исходник был единым для всех трёх сред.
- Тройной parity проверяется для `agent_runtime.kenga`, `agent_json.kenga` и
  `json_tree.kenga`; остальные WASM-примеры сравниваются WASM ↔ lite.

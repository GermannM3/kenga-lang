# Путь к самостоятельности (без Rust, потом без C)

Kenga должна **жить на себе**. C и Rust — подмости.

## Сейчас (3.15)

| Слой | Без Rust? | Без C? |
|---|---|---|
| Living runtime | ✅ `kenga-lite` целиком из `rt_*.kenga` (типы, Prophet, tensor, tape, compiler, VM) | ❌ C99 glue / gcc |
| Word-LM / tape / tensor / Prophet / chat | ✅ | ✅ списки (`native_ml` / `chat.kenga`); CRT: байты, stdin |
| Компилятор на Kenga | ✅ **`more.kenga`**: `kenga-lite run file` → more VM; сьют без аргументов | ❌ CRT |
| Emit на Kenga | ✅ **`lower_c`** + **`lower_kv`/`rt_kval`** + **`bc_src_c`** + **`wasm.kenga`** (WebAssembly) | ❌ gcc/cl для C-emit; ✅ **WASM-цель без C-компилятора и C-рантайма** |
| Native из `.kenga` | ✅ agent / net / **birth** (`bc_from_birth.c` → пишет `kenga_born.kenga`) / **`argc_more`** (`bc_from_argc.c` через `g_kargc`/`g_kargv`) | ❌ |
| WASM из `.kenga` | ✅ **`kenga/emit/wasm.kenga`** — эмиттер на Kenga, без C-кодогенерации; i64/f64/str/list/for-in, вложенные/смешанные списки, `struct`, **Map + JSON runtime** (`map_*`, `json_parse`/`json_encode`/`json_field`/`json_at`/`json_eq`/`json_set_at`/…), bool/null, `agent_json.kenga`, `json_tree.kenga`, `agent_runtime.kenga`, `living_agent.kenga` (Stage 4 Living Intelligence: fixed-point i64 MLP, replay, adaptive growth/rollback, versioned snapshot), `living_agent_smoke.kenga`, `living_agent_v2.kenga` (Stage 4.1: A_guard/закрытый A_test, seeds 201–205, raw/normalized/canonical bytes) и `living_agent_v2_smoke.kenga`, `general_agent.kenga` (Stage 5 Transfer/Continual/Self-Improvement + portable Prophet-compatible layer, memory 512 MiB bump-heap) и `general_agent_smoke.kenga` (тройной паритет WASM/lite/more-VM), `general_agent_v2.kenga` / `general_agent_v2_smoke.kenga` (Stage 5.5: расширенный Transfer/детектор, отдельный Iris-3, 5 continual-вариантов, 36-сетка Self-Improvement; four-field parity; `docs/GENERAL_AGENT_V2.md`), `general_agent_v3.kenga` / `general_agent_v3_smoke.kenga` (Stage 5.6 Experience Intelligence: Memory Value/Selection/Capacity, four-field parity; `docs/GENERAL_AGENT_V3.md`), `general_agent_v4.kenga` / `general_agent_v4_smoke.kenga` (Stage 5.7 Memory-Driven Learning: 2×2 storage×retrieval + fixed H2/H4 vs H8; `docs/GENERAL_AGENT_V4.md`), MLP XOR, Data Engine | ✅ **нет C-компилятора/C-рантайма**; JS-host ~50 строк (`scripts/wasm-run.mjs`, только 3 print-импорта) |
| Каталог замены Rust | ✅ **`kenga/`** + `docs/REPLACE_RUST.md` + `bootstrap/generated/_bc_path.txt` (host → guest) | — |
| Полный CLI | ✅ self-host `kenga` (C99-хост), без Rust | ❌ |

## Лестница

1. Lite host (C) — living без Rust.  
2. **`kenga/compiler`** — компилятор и VM на Kenga (заменил `src/compiler.rs`).  
3. **`lower_c` / `lower_kv`** вытесняют `codegen.rs`.  
4. **`bc_src_c`**: parse `.kenga` → bytecode → generated C VM. Сетка: **`kenga_net.kenga`**. Birth: **`kenga_birth.kenga`** → native C пишет программу. Запуск одного файла: **`scripts\bc-run.cmd`**.  
5. Emit lite runtime закрыт: `kenga_lite.c` только includes. Дальше — VM на Kenga без C.  
6. Releases: `kenga` и `kenga-lite` собираются из C99-хоста; `src/` удалён (ветка `rust-legacy`).  
7. Пользовательский `kenga-lite run file.kenga` — **more VM**. `kenga-lite chat` — `chat.kenga` + `ml_host` (списки). Lite compiler без C-fallback на `t_*`/`ag_*`/`memory_*`: только `ml_host`. `read_bytes` — CRT в VM. OpenCL / C Prophet / C tensor / C tape **не линкуются**. C host = CRT + events.

Карта модулей: **`docs/REPLACE_RUST.md`**.

## Команды

```bat
bootstrap\build.cmd
scripts\freedom-smoke.cmd
scripts\bc-run.cmd examples\ml\kenga_birth.kenga
bootstrap\bin\kenga-lite.exe run kenga\compiler\more.kenga
bootstrap\bin\kenga-lite.exe run kenga\emit\lower_c.kenga
bootstrap\bin\kenga-lite.exe run kenga\emit\rt_kval.kenga
bootstrap\bin\kenga-lite.exe run kenga\emit\rt_kval_mem.kenga
bootstrap\bin\kenga-lite.exe run kenga\emit\rt_kval_tensor.kenga
bootstrap\bin\kenga-lite.exe run kenga\emit\rt_kval_tape.kenga
bootstrap\bin\kenga-lite.exe run kenga\emit\rt_cli.kenga
bootstrap\bin\kenga-lite.exe run kenga\emit\rt_mem.kenga
bootstrap\bin\kenga-lite.exe run kenga\emit\rt_host.kenga
bootstrap\bin\kenga-lite.exe run kenga\emit\rt_val.kenga
bootstrap\bin\kenga-lite.exe run kenga\emit\rt_lex.kenga
bootstrap\bin\kenga-lite.exe run kenga\emit\rt_arena.kenga
bootstrap\bin\kenga-lite.exe run kenga\emit\rt_parse.kenga
bootstrap\bin\kenga-lite.exe run kenga\emit\rt_loop.kenga
bootstrap\bin\kenga-lite.exe run kenga\emit\rt_prog.kenga
bootstrap\bin\kenga-lite.exe run kenga\emit\rt_scan.kenga
bootstrap\bin\kenga-lite.exe run kenga\emit\rt_expr.kenga
bootstrap\bin\kenga-lite.exe run kenga\emit\rt_factor.kenga
bootstrap\bin\kenga-lite.exe run kenga\emit\rt_stmt.kenga
bootstrap\bin\kenga-lite.exe run kenga\emit\rt_compile.kenga
bootstrap\bin\kenga-lite.exe run kenga\emit\rt_print.kenga
bootstrap\bin\kenga-lite.exe run kenga\emit\rt_vm.kenga
bootstrap\bin\kenga-lite.exe run kenga\emit\rt_selftest.kenga
bootstrap\bin\kenga-lite.exe run kenga\emit\rt_types.kenga
bootstrap\bin\kenga-lite.exe run kenga\emit\rt_prophet.kenga
bootstrap\bin\kenga-lite.exe run kenga\emit\rt_tensor.kenga
bootstrap\bin\kenga-lite.exe run kenga\emit\rt_tape.kenga
bootstrap\bin\kenga-lite.exe run kenga\emit\rt_events.kenga
bootstrap\bin\kenga-lite.exe run kenga\emit\rt_net.kenga
bootstrap\bin\kenga-lite.exe run kenga\emit\rt_str.kenga
bootstrap\bin\kenga-lite.exe run kenga\emit\rt_chat.kenga
bootstrap\bin\kenga-lite.exe run kenga\emit\lower_kv.kenga
```

`lower_kv` пишет в `bootstrap/generated/` (KVal runtime + agent/str/lex native).

## Честно

Большая LLM / GPU — позже. Сейчас: **компилятор и LM на том же языке**, что память.  
Бот `examples/telegram_bot.kenga` — тот же more + Prophet, без Python.  
Rust-реализация — в ветке `rust-legacy`; в `main` её больше нет.

# Self-host

## Свобода от Rust

```bat
bootstrap\build.cmd
kenga run --lite examples\selfhost\struct_lite.kenga
kenga run --lite examples\selfhost\float_lite.kenga
kenga run --lite examples\hello.kenga
```

```bash
bash bootstrap/build.sh
kenga run --lite examples/hello.kenga
```

Linux/macOS/Git Bash: `docs/UNIX.md`.

`*_lite.kenga` и `examples/selfhost/` автоматически идут в C-lite, если бинарник собран.

Prophet Memory на lite (без Rust):

```bat
bootstrap\bin\kenga-lite.exe run examples\prophet.kenga
kenga run --lite examples\prophet.kenga
```

### Emit: Kenga → C

```bat
kenga emit-c in.kenga -o out.c          :: lower_c: i64-списки, быстрый C
kenga emit-c --kv in.kenga -o out.c     :: lower_kv: KVal, строки и гетеро-списки
kenga build in.kenga -o app             :: emit-c + компиляция в нативный бинарь
```

Полный chicken-egg из `examples/selfhost/kenga_lite.kenga` (без Rust-хоста):

```bat
bootstrap\rebuild-from-kenga.cmd
```

Цепочка: `kenga_lite.kenga` → `kenga emit-c --kv` → C99 → `kenga-lite-gen.exe` → `kenga-lite ok`.
Скрипт `bootstrap/rebuild-from-kenga.sh` — то же для Unix.

Полный self-host компилятор (`kenga/compiler/more.kenga`, с тензорами/autograd/памятью/событиями) тоже собирается без Rust:

```bat
bootstrap\rebuild-more.cmd
```

Цепочка: `more.kenga` → `kenga emit-c --kv` → C99 (471 КБ) → `kenga-more-gen.exe` → весь
внутренний self-test (`kenga-more ok`); сгенерированный бинарь умеет запускать пользовательские
файлы: `bootstrap\bin\kenga-more-gen.exe examples\hello.kenga`. Скрипт `bootstrap/rebuild-more.sh` — Unix.

### Доказательство фикс-пойнта одной командой

```bash
bash scripts/selfhost-proof.sh          # Linux / macOS / Git Bash
scripts\selfhost-proof.cmd              # Windows (gcc)
```

Что делает (то же самое гоняется в CI):
1. `gen0`: C99-хост `kenga-lite` → `emit-c --kv kenga/compiler/more.kenga` → `more.gen0.c` → gcc → `kenga-more-gen1`;
2. `gen1` прогоняет весь self-test (`kenga-more ok`);
3. `gen1` сам исполняет `kenga/emit/lower_kv.kenga` на `more.kenga` → `more.gen2.c`;
4. **`gen0.c == gen2.c` побайтово** (фикс-пойнт: компилятор, собранный из Kenga, выдаёт ровно тот же C);
5. `gen2` тоже проходит self-test и исполняет `examples/hello.kenga`.

Это и есть воспроизводимость без Rust: цепочка `C99-хост → more.kenga → native → more.kenga → native`
замыкается, а CI-шаг `Self-host proof` падает, если фикс-пойнт или любой self-test сломан.

## Лестница на чистой Kenga (хост C99, без Rust)

| Step | File | What |
|---|---|---|
| 1 | `arith.kenga` | expr eval |
| 2 | `mini.kenga` | variables |
| 3 | `iffy.kenga` | if / cmp |
| 4 | `loopfn.kenga` | while + fn |
| 5 | `bytecode.kenga` | stack VM + emit assign/expr |
| 6 | `bc_while.kenga` | bytecode while via JMP/JMPF |
| 7 | `bc_fn.kenga` | bytecode functions CALL/RET |
| 8 | `kenga/compiler/lite.kenga` | i64 VM: `for i in a..b`, `break`/`continue`, `match` i64 |
| 9 | `kenga_more.kenga` | f64 + lists + println/assert/round |
| 10 | `kenga/compiler/more.kenga` | for / elif / struct / import / events / map / json_set / match str / host I/O |
| 11 | `kenga/emit/lower_c.kenga` | recursive Kenga→C99 (agent, lists, struct, f64, import) |
| 12 | `kenga/emit/lower_kv.kenga` + `rt_kval` | tagged KVal path (str/ord/lex/parse) |
| 13 | `opcodes_c` + `bc_vm_c` + `bc_compile_c` + **`bc_src_c`** | opcodes + VM + while→bytecode→native → `bc_one_out.exe` через `gcc`/`cl` |

```bash
kenga run --lite kenga/compiler/more.kenga
bootstrap/bin/kenga-lite.exe run kenga/emit/lower_c.kenga
bootstrap/bin/kenga-lite.exe run kenga/emit/lower_kv.kenga
bootstrap/bin/kenga-lite.exe run kenga/emit/bc_compile_c.kenga
scripts/freedom-smoke.cmd                # more + emit → C → native
scripts/bc-run.cmd                       # .kenga → bc_one_out.exe (gcc/cl)
```

До полного chicken-egg: см. **`docs/INDEPENDENCE.md`**.  
Codegen без Rust: `lower_c` / `lower_kv` / `rt_kval` / `bc_compile_c` / `bc_src_c`.

## emit-c: tagged KVal

`kenga emit-c` / `kenga build` используют **tagged `KVal`** runtime (i64 / f64 / str / list-handle), как lite VM:

- `list` → `int64_t` handle в глобальный heap (`klist_new`, `klist_push_val`, …)
- индекс списка → `KVal`; в арифметике/сравнениях — `kval_as_i64` / `kval_as_f64` / `kval_as_list` / `kval_as_str`
- nested / hetero lists: `[[1,2], 3]`, строки в списках — ок
- `f64` / `round` — нативные `double` + `llround`

Пример: `examples/selfhost/nested_lists.kenga`.

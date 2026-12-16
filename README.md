<p align="center">
  <img src="assets/banner.jpg" alt="Kenga" width="640"/>
</p>

<p align="center">
  <strong>Kenga</strong> — язык со своим компилятором, VM и выходом в C99/WebAssembly<br/>
  MIT · ~140 KB host · без pip и cargo
</p>

<p align="center">
  <a href="https://github.com/GermannM3/kenga-lang/actions/workflows/ci.yml"><img src="https://github.com/GermannM3/kenga-lang/actions/workflows/ci.yml/badge.svg" alt="CI"/></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-2ee6d6?labelColor=12151a" alt="MIT"/></a>
  <a href="https://marketplace.visualstudio.com/items?itemName=Kenga-ai.kenga"><img src="https://img.shields.io/visual-studio-marketplace/v/Kenga-ai.kenga?label=VS%20Marketplace&color=5b9dff&labelColor=12151a" alt="VS Marketplace"/></a>
  <a href="https://github.com/GermannM3/kenga-lang/releases"><img src="https://img.shields.io/github/v/release/GermannM3/kenga-lang?include_prereleases&color=5b9dff&labelColor=12151a" alt="release"/></a>
</p>

---

## 30 секунд

```powershell
git clone https://github.com/GermannM3/kenga-lang.git
cd kenga-lang
bootstrap\build.cmd
bootstrap\bin\kenga-lite.exe run examples\hello.kenga
```

Печатает `hello from kenga` и `42`. Хост — C99, ~140 KB. Rust и Python для этого не нужны.

```kenga
fn main() -> i64 {
    println("hello from kenga");
    return 0;
}
```

## 60 секунд: killer demo без клона репозитория

Один release-бинарь + один файл `kenga_demo.kenga` (скачивается ассетом из Release). Внутри — MLP 4→10→3 на встроенном Iris (150 строк), обучение с нуля и int8-инференс через `qdot_i8`, без импортов и stdlib. ~1 секунда.

```bash
curl -LO https://github.com/GermannM3/kenga-lang/releases/latest/download/kenga-linux-x86_64.tar.gz
tar xzf kenga-linux-x86_64.tar.gz
curl -LO https://github.com/GermannM3/kenga-lang/releases/latest/download/kenga_demo.kenga
./kenga run kenga_demo.kenga
```

Windows (PowerShell):

```powershell
Invoke-WebRequest https://github.com/GermannM3/kenga-lang/releases/latest/download/kenga-windows-x86_64.zip -OutFile kenga.zip
Expand-Archive kenga.zip -DestinationPath .
Invoke-WebRequest https://github.com/GermannM3/kenga-lang/releases/latest/download/kenga_demo.kenga -OutFile kenga_demo.kenga
.\kenga.exe run kenga_demo.kenga
```

Ожидаемый хвост: `f64 MLP accuracy: 147/150`, `int8 qdot_i8 accuracy: 147/150`, `kenga demo ok: one binary, one file, no imports`. macOS: `kenga-macos-arm64.tar.gz` / `kenga-macos-x86_64.tar.gz`. Из клона репозитория: `kenga-lite run --lite examples\kenga_demo.kenga` (~1 с; без `--lite` в корне репо demo пойдёт через more-VM и будет медленнее). CI проверяет этот сценарий, копируя бинарь и demo в пустой каталог.

Замеры и честные победы/поражения (Iris, int8 qdot, packed-память, living drift) против Python/NumPy/PyTorch/C: [docs/BENCH.md](docs/BENCH.md). Справочник: [docs/LANGUAGE.md](docs/LANGUAGE.md) · спека: [docs/SPEC.md](docs/SPEC.md) · self-host: [docs/SELFHOST.md](docs/SELFHOST.md).

## WASM без C-компилятора

`kenga/emit/wasm.kenga` — независимый backend, **написанный на Kenga**: он компилирует `.kenga` в стандартный WebAssembly (hex) без C-кодогенерации, C-компилятора и C-рантайма. Запуск — Node/браузер через `scripts/wasm-run.mjs` (~50 строк JS-host):

```bash
kenga emit-wasm examples/hello.kenga -o hello.hex
node scripts/wasm-run.mjs hello.hex
# hello from kenga
# 42
```

В репозитории: `bootstrap\bin\kenga-lite.exe emit-wasm examples\selfhost\wasm_data.kenga -o wasm_data.hex` — мини «Data Engine»: `json_parse`, обход массива (`json_len`/`json_at`), фильтрация/агрегация, map и `json_encode`; рядом `wasm_map.kenga` (Map + dyn + `to_str(f64)`), `wasm_report.kenga` (текстовый отчёт через `split`/`ord`/`to_str`) и `wasm_nn.kenga` (MLP 2→4→1 учится XOR 4/4) — всё целиком в WebAssembly без C-компилятора/C-рантайма (2–9 КБ wasm); проверка всех примеров: `bash scripts/wasm-smoke.sh` / `scripts\wasm-smoke.cmd` — 13 примеров, вывод сверяется с нативным lite-хостом (`run --lite`). Поддержаны `i64`, `f64` (`to_str`/JSON/`round`/печать), `str` (concat/`==`/`slice`/`index_of`/`starts_with`/`split`/`ord`), однородные списки (`for x in xs`), Map runtime (`map_new/set/get/has`, `len`), JSON runtime (`json_parse`/`json_encode`/`json_field`/`json_at`/`json_has`/`json_len`/`json_i64`/`json_f64`/`json_str` + `dyn_*`), функции/рекурсия и control flow. В release v3.15.0 (где ещё нет сабкоманды `emit-wasm`) работает `kenga run wasm.kenga file.kenga file.hex` с ассетами `wasm.kenga` + `wasm-run.mjs` из Releases. Честный список того, что ещё не поддержано (вложенные списки, `list`-параметры, `dyn`-арифметика без скалярного операнда, struct/enum/match, события, import, GC; в репозитории без `--lite` default `run` идёт в more-VM, где новых JSON API ещё нет): [docs/WASM.md](docs/WASM.md). CI проверяет WASM-цель и standalone-раскладку release-архива. Подсветка `.kenga` — [Marketplace](https://marketplace.visualstudio.com/items?itemName=Kenga-ai.kenga) (3.13.0). Unix: [docs/UNIX.md](docs/UNIX.md). Сайт языка: [germannm3.github.io/kenga-lang](https://germannm3.github.io/kenga-lang/) (`docs/index.html`, Pages через `.github/workflows/pages.yml`). Хаб экосистемы: [germannm3.github.io](https://germannm3.github.io/).

GitHub Linguist ещё не знает `.kenga` (порог: тысячи публичных файлов у разных авторов). TextMate-грамматика уже отдельно: [kenga-grammar](https://github.com/GermannM3/kenga-grammar). Черновик PR: `editors/linguist/`. Полоска «Kenga» на github.com появится после их релиза, не после нашего пуша.

---

## Что это

Язык. Компилятор `kenga/compiler/more.kenga` написан на Kenga. Байткод-VM. Emit в C (`lower_c`, `lower_kv`, `bc_src_c`) и **в WebAssembly** (`kenga/emit/wasm.kenga`, без C-компилятора и C-рантайма). Весь код — в `kenga/` и `bootstrap/`.

Rust из дерева удалён (3.15): сборка, CI, Release и тесты идут только на Kenga + C99-хост. Исходная Rust-реализация сохранена в ветке `rust-legacy` и в истории git (теги ≤ v3.14). C пока остаётся bootstrap-хостом (`kenga_lite.c`) и native-сборкой через gcc/cl, но это уже не единственный путь: WASM-цель полностью написана на Kenga и не проходит через C-кодогенератор.

В языке же: тензоры, tape-autograd, память `remember` / `foresee`, события. Это библиотека рантайма, не отдельный продукт.

---

## Язык

`fn` `let` `if`/`else if` `while` `for`/`step` `break`/`continue` · i64/f64/str/list/struct · `match`/`enum` · `+=` · `& | ^ ~ << >>` · `0x`/`0b` · `slice`/`index_of`/`starts_with`/`split` · `map_*`/`json_set` · import · events · HTTP/JSON · интерполяция `"a${x}b"` · деструктуризация `let (a, b) = e` · тернарник `c ? a : b` · `match` по строкам · int8-квантизация (`stdlib/quant.kenga`) · `append_file`.

Три исполнения одного диалекта: lite C VM, more-VM, bytecode→native (`scripts\bc-run.cmd`). Дыры и таблица: [docs/DIALECT_GAP.md](docs/DIALECT_GAP.md).

```bat
bootstrap\bin\kenga-lite.exe run examples\selfhost\bitops.kenga
bootstrap\bin\kenga-lite.exe run examples\selfhost\hex_lab.kenga
bootstrap\bin\kenga-lite.exe run examples\selfhost\struct_lite.kenga
bootstrap\bin\kenga-lite.exe run examples\selfhost\str_lab.kenga
bootstrap\bin\kenga-lite.exe run examples\selfhost\net_lite.kenga
```

Telegram-бот (токен в env): `examples/telegram_bot.kenga` — файл + Пророк 16-d, учит с чата. VPS: [docs/VPS.md](docs/VPS.md).

Пророки — модели с телом в файле, которые создаются на самом языке (память, генераторы Kenga-кода, энкодеры 42M на HF): [docs/PROPHETS.md](docs/PROPHETS.md).

C остаётся bootstrap-хостом (`kenga_lite.c` — каркас из ~90 строк includes) и сборкой native через gcc/cl. Независимая от C цель — `emit-wasm` (WebAssembly, без C-компилятора и C-рантайма; см. [docs/WASM.md](docs/WASM.md)).

---

## Установка

```bash
bootstrap\build.cmd          # Windows
bash bootstrap/build.sh      # Linux / macOS / Git Bash
```

Native exe из своего файла (нужен gcc или cl):

```bat
scripts\bc-run.cmd examples\hello.kenga
```

Пересобрать хост: `bootstrap\build.cmd`. Свои программы компилировать в нативный C/exe: `kenga emit-c` / `kenga build` (см. ниже). Chicken-egg работает для обоих компиляторов:
`bootstrap\rebuild-from-kenga.cmd` (lite) и `bootstrap\rebuild-more.cmd` (полный `more.kenga` → C99 → exe, проходит весь self-test `kenga-more ok`). Доказательство фикс-пойнта одной командой: `bash scripts/selfhost-proof.sh` (или `scripts\selfhost-proof.cmd`) — gen1, собранный из Kenga, компилирует `more.kenga` в побайтово тот же C (gen0.c == gen2.c).

CLI `kenga` из [Releases](https://github.com/GermannM3/kenga-lang/releases) — self-host сборка из C99-хоста (`bootstrap/kenga_lite.c`), без Rust. В архиве также `kenga-lite`. Rust-реализация — в ветке `rust-legacy`.

```
kenga run <file.kenga>        # исполнение
kenga eval '<src>'            # выражение
kenga emit-c <in> -o out.c    # Kenga -> C99
kenga emit-wasm <in> -o out.hex # Kenga -> WebAssembly hex (без C)
kenga build <in> -o app       # Kenga -> нативный бинарь
kenga chat [mind.km] [--script file]
kenga demo                    # examples/showcase.kenga
kenga version | help
```

`kenga-lite` — то же самое имя команд (в архивах Release лежат оба: `kenga` и `kenga-lite`).

---

## Дерево

```
kenga/            канон: compiler + emit
bootstrap/        C99 host
examples/         язык, selfhost, упражнения
editors/vscode/   грамматика (VSIX 3.13.0)
stdlib/           модули на Kenga (quant, nn, str, mind, ...)
```

Учить: [docs/LEARN.md](docs/LEARN.md) · упражнения: [docs/EXERCISES.md](docs/EXERCISES.md) · тур: [docs/TOUR.md](docs/TOUR.md) · карта вместо Rust: [docs/REPLACE_RUST.md](docs/REPLACE_RUST.md).

Книга языка: [book/](book/) — хроника, не научная монография.

## Лицензия

[MIT](LICENSE) © Kenga AI / [GermannM3](https://github.com/GermannM3)

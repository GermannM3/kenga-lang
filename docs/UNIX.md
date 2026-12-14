# Linux / macOS / Git Bash

PowerShell ≠ bash. В bash `#` — комментарий **до конца строки**, а вставка
целого блока из чата иногда глотает следующие команды. Запускай **по одной**.

## Установка

Бинарь `kenga` (он же `kenga-lite`) — один C99-хост, Rust не нужен.

## Без Rust

1. Скачай архив с [Releases](https://github.com/GermannM3/kenga-lang/releases)  
   (`kenga-linux-x86_64.tar.gz` / `kenga-macos-arm64.tar.gz` / …).
2. `chmod +x kenga kenga-lite` и положи в `PATH` или в корень клона.
3. `git clone` репо (нужны `examples/`).
4. `kenga demo`

Сборка из исходников (только C-компилятор):

```bash
bash bootstrap/build.sh
./bootstrap/bin/kenga-lite run examples/hello.kenga
./bootstrap/bin/kenga-lite run examples/native_lists.kenga
./bootstrap/bin/kenga-lite run examples/selfhost/str_lab.kenga
kenga run --lite examples/selfhost/for_lite.kenga
# бот: TELEGRAM_BOT_TOKEN=… ./bootstrap/bin/kenga-lite run examples/telegram_bot.kenga
```

macOS: если нет `cc` → `xcode-select --install`.

## Smoke

```bash
bash scripts/unix-smoke.sh
```

## Что умеет `kenga`

Memory, Tensor, tape-autograd (`ag_*`), события, HTTP/JSON, int8-инференс и
`stdlib/nn` — всё в одном self-host бинаре. Rust-реализация — в ветке `rust-legacy`.
Дорога: `docs/ROADMAP.md`.

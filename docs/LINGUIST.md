# GitHub Linguist: как добавить `.kenga`

Коротко: подсветка и определение языка на github.com идут через
[github-linguist/linguist](https://github.com/github-linguist/linguist), а не через
расширение VS Code. Готовый черновик PR лежит в [`editors/linguist/`](../editors/linguist/),
пошаговая инструкция — в [`editors/linguist/HOW_TO_PR.md`](../editors/linguist/HOW_TO_PR.md).

## Что уже готово

| Артефакт | Где |
|---|---|
| TextMate-грамматика `source.kenga` (MIT) | [GermannM3/kenga-grammar](https://github.com/GermannM3/kenga-grammar) |
| Сниппет для `lib/linguist/languages.yml` | `editors/linguist/languages.yml` |
| Примеры для `samples/Kenga/` (не hello world) | `editors/linguist/samples/*.kenga` |
| Инструкция по PR | `editors/linguist/HOW_TO_PR.md` |
| Расширение VS Code / Marketplace | `editors/vscode/`, издатель `Kenga-ai` (3.13.0) |

`languages.yml` уже содержит `type: programming`, расширение `.kenga`,
`tm_scope: source.kenga`, цвет `#2ee6d6` и алиас `kenga`; `language_id`
генерируется в клоне Linguist командой `script/update-ids`.

## Что нужно для PR

1. Форкнуть `github-linguist/linguist`, выполнить `bundle install`.
2. Вставить блок из `editors/linguist/languages.yml` в `lib/linguist/languages.yml`
   (по алфавиту между `KakouneScript` и `KerboScript`, без `language_id`).
3. Подключить грамматику:
   `script/add-grammar https://github.com/GermannM3/kenga-grammar`.
4. Положить примеры в `samples/Kenga/` — 4–6 разнообразных файлов (функции/рекурсия,
   структуры, битовые операции, ML/Prophet, self-host), не `hello.kenga`; MIT-заголовок
   и без внешних зависимостей. Черновики уже в `editors/linguist/samples/`.
5. `script/update-ids`, затем `bundle exec rake test` (или профильный тест Linguist).
6. Открыть PR только в `github-linguist/linguist`, в описании — ссылка на грамматику
   (MIT) и на kenga-lang. Не дублировать PR/issue.

## Порог и честные ожидания

Linguist принимает новые языки, когда язык уже заметен в публичном GitHub, а не только
в одном авторском репозитории. Ориентир из `CONTRIBUTING.md` — **тысячи файлов
`.kenga` у разных авторов**. Проверка через GitHub Code Search (нужен вход):

```text
https://github.com/search?type=code&q=NOT+is%3Afork+path%3A*.kenga
https://github.com/search?type=code&q=NOT+is%3Afork+NOT+user%3AGermannM3+path%3A*.kenga
```

- Считать нужно **уникальные репозитории/авторов**, а не строки в одном репо.
- Пока порог не набран, PR почти наверняка отклонят или отложат — это нормально.
- `.gitattributes` в kenga-lang помечает generated/vendored, чтобы не раздувать статистику
  своего репо; не пытайтесь искусственно накрутить счётчики.
- Язык уже подсвечивается в VS Code через Marketplace-расширение и TextMate-грамматику;
  полоска «Kenga» на github.com появится только после релиза Linguist с вашим PR.

## Когда PR имеет смысл

- есть публичные проекты других авторов с `.kenga` (не форки и не зеркала);
- грамматика стабильна и покрывает актуальный синтаксис (`fn`, `let`, `struct`, `enum`,
  `match`, `for`, `import`, строки с интерполяцией, `//` и `/* */`);
- в `editors/linguist/samples/` лежат свежие примеры, проходящие `kenga-lite run`.

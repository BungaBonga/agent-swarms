# Как открыть Agent Swarms в ResearcherOS

Код и результаты находятся в `main`. [Дерево, карточки и отчёты](https://github.com/BungaBonga/agent-swarms/tree/koi/research/koi-structure) хранятся в ветке `koi/research` того же репозитория. Для просмотра [обзора публикаций](literature/README.md) учётная запись Zotero не требуется.

## Через настольное приложение

1. Установите [ResearcherOS](https://github.com/CognitiveAISystems/ResearcherOS#installation) и Git 2.42 или новее. В свободной папке выполните команды ниже. Обычный клон сохраняет ссылки на обе ветки.

   ```bash
   git clone https://github.com/BungaBonga/agent-swarms.git
   git -C agent-swarms branch --remotes --list origin/koi/research
   ```

2. Убедитесь, что в выводе есть `origin/koi/research`. Если строка отсутствует, проверьте доступ к ветке перед продолжением.
3. При первом запуске на новом компьютере ответьте **Нет** на вопрос о предыдущем подключении. Нажмите **Выбрать репозиторий** и укажите папку `agent-swarms`.
4. На экране **В репозитории уже есть дерево** выберите `koi/research` и нажмите **Продолжить в этом дереве**. Если приложение предлагает создать новое дерево, остановитесь и проверьте шаг 2.

Команда `git -C agent-swarms worktree list` покажет две рабочие папки с ветками `main` и `koi/research`. Локальная ссылка `agent-swarms/koi-research/koi-structure/project.md` ведёт к дереву исследования.

## Через терминал на Linux или macOS

Это второй способ для чистого клона после шага 2. Из той же папки, где находится каталог `agent-swarms`, выполните команды с Python 3.12. Указаны зависимости только для подключения и проверки дерева.

```bash
git clone https://github.com/CognitiveAISystems/ResearcherOS.git
export KOI_WORKSPACE="$PWD" KOI_SCAN_ROOTS="$PWD"
cd ResearcherOS
git checkout --detach 2d8dd2347a7d879a4ffec9d67a8ea1e8c3bf97d2
python3 -m venv .venv
.venv/bin/python -m pip install "PyYAML>=6" "pydantic>=2,<3"
.venv/bin/python -m koi.projects.install_cli --scan-root "$KOI_WORKSPACE" classify ../agent-swarms
```

При результате `"case": "integrated"` подключите существующее дерево. Если видите `already_ok`, выполните только проверку. При другом результате не запускайте установку.

```bash
.venv/bin/python -m koi.projects.install_cli --scan-root "$KOI_WORKSPACE" install ../agent-swarms --no-push
.venv/bin/python -m koi.projects.structure_cli agent-swarms check
```

Пустой список `"changes": []` означает, что исправлений в структуре карточек не требуется. Команда с параметром `--no-push` не отправляет изменения на GitHub. Подробнее о подключении через свою среду разработки читайте в [инструкции ResearcherOS](https://github.com/CognitiveAISystems/ResearcherOS/blob/2d8dd2347a7d879a4ffec9d67a8ea1e8c3bf97d2/skills-instalation.md).

## Подключение личной коллекции Zotero

1. В Zotero выберите **Файл → Импорт → Файл** и [импортируйте](https://www.zotero.org/support/kb/importing_standardized_formats) [collection.ris](literature/collection.ris) в новую коллекцию **Agent Swarms**. Проверьте наличие восьми записей и [синхронизируйте](https://www.zotero.org/support/sync) библиотеку.
2. Создайте [ключ Zotero](https://www.zotero.org/settings/keys) с доступом к чтению личной библиотеки. В проекте ResearcherOS откройте **Related work → Zotero**, введите ключ и User ID, затем нажмите **Подключить**. Выберите папку **Agent Swarms** и при необходимости нажмите **Подключить** ещё раз, чтобы загрузить записи. Храните ключ вне Git.

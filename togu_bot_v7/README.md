на компьютерные сети# TOGU Bot v7

Чат-бот для абитуриентов ТОГУ. Бот использует базу знаний из DOCX файлов и отвечает на вопросы посредством RAG-контура и локальных эмбеддингов.

## Запуск проекта

1. Установите зависимости:
   ```bash
   pip install -r requirements.txt
   pip install python-docx
   ```

2. Убедитесь, что настроены переменные окружения в файле `.env` (в частности настройки базы данных StarRocks и URL для Ollama).

3. Загрузите базу знаний из папки `docs/`:
   ```bash
   python tools/kb_manager.py add-dir docs/
   ```

4. Запустите API сервер:
   ```bash
   python api.py
   ```

## Управление базой знаний (KB Manager)

Для работы с базой знаний используется специальный CLI инструмент:

- **Добавить документ**:
  ```bash
  python tools/kb_manager.py add docs/Приёмная_комиссия.docx
  ```
- **Добавить с указанием темы**:
  ```bash
  python tools/kb_manager.py add docs/Общежитие.docx --topic dormitory
  ```
- **Добавить все документы из папки**:
  ```bash
  python tools/kb_manager.py add-dir docs/
  ```
- **Посмотреть список документов**:
  ```bash
  python tools/kb_manager.py list
  ```
- **Посмотреть содержимое документа (чанки)**:
  ```bash
  python tools/kb_manager.py show DOC_ID
  ```
- **Удалить документ**:
  ```bash
  python tools/kb_manager.py delete DOC_ID
  ```
- **Обновить документ**:
  ```bash
  python tools/kb_manager.py update docs/Приёмная_комиссия.docx
  ```
- **Пересобрать скрипты (быстрые ответы)**:
  ```bash
  python tools/kb_manager.py build-scripts
  ```
- **Статистика**:
  ```bash
  python tools/kb_manager.py stats
  ```

API доступно по умолчанию на порту 9033. Используйте эндпоинт `/ask` для получения ответов на вопросы.

# Как проверить работу

## Проверка на GitHub

Откройте последний успешный запуск для ветки `main`. В сводке **Unit · API · Contract · System** видны результаты по группам. В журнале шага **Запустить 25 сценариев в Docker Compose** перечислен каждый ID. Файл `pytest-results` содержит тот же результат в формате JUnit XML. [Открыть GitHub Actions](https://github.com/pydjangler/yandex-testing-compute-cloud-service/actions/workflows/check.yml?query=branch%3Amain)

## Проверка на своём компьютере

Понадобятся Git и запущенный Docker с Compose v2, поддерживающим `up --wait`. В Windows команды можно выполнить в Git Bash с запущенным Docker Desktop в режиме Linux-контейнеров. При первом запуске нужен интернет для загрузки образов и зависимостей.

```sh
git clone https://github.com/pydjangler/yandex-testing-compute-cloud-service.git
cd yandex-testing-compute-cloud-service
./scripts/check.sh
```

**Ожидаемый итог — `25 passed`.** Скрипт собирает образ, запускает API, PostgreSQL и HTTP-заглушки, ждёт готовности и выполняет тесты. Для проверки создаётся отдельный временный том БД. После прогона скрипт удаляет тестовый стенд и возвращает код pytest. При ошибке в вывод также попадают журналы контейнеров.

| Группа | Количество | Что выполняется |
|---|---:|---|
| Unit | 6 | Чистые функции валидации и расчёта цены. [Исходник](../tests/unit/test_rules.py) |
| API | 6 | Публичный маршрут Flask через тестовый клиент. Бизнес-правила настоящие, вызовы провайдеров фиксируют mock-объекты, сохранённые записи доступны в памяти. [Исходник](../tests/api/test_reservations.py) |
| Contract | 8 | Настоящие HTTP-адаптеры и заглушки провайдеров в отдельном контейнере. Проверяются JSON запросов и ответов, HTTP-статусы и использование результата потребителем. [Исходник](../tests/contract/test_contracts.py) |
| System | 5 | Запросы по сети к собранному сервису. Проверяются строки в PostgreSQL 16, журнал HTTP-заглушек и их активные холды и ресурсы. [Исходник](../tests/system/test_system.py) |

В S3 временное ограничение таблицы отклоняет `INSERT` после успешного ответа инфраструктуры. В S4 два потока отправляют запросы от разных пользователей. Заглушка дожидается обоих непосредственно перед выделением последнего ресурса в `zone-a`. Тест сверяет победителя с записью в БД и проверяет снятие холда проигравшего.

## Один запрос вручную

Из корня репозитория запустите демонстрационный стенд. API будет доступен на `127.0.0.1:8080`.

```sh
docker compose build api
docker compose up -d --wait api
curl -i http://127.0.0.1:8080/reservations \
  -H 'Content-Type: application/json' \
  -d '{"userId":"user-1","instanceType":"small","zone":"zone-a","durationHours":60,"osImageId":"os-1"}'
```

Ожидайте `201 Created`, новый `reservationId`, `totalCost: 6000` и `billingStartsIn: 30`. Запись можно посмотреть в контейнере PostgreSQL.

```sh
docker compose exec db psql -U compute -d compute -c 'SELECT reservation_id, resource_id, total_cost FROM reservations;'
docker compose down
```

Команда `down` сохраняет демонстрационные данные в Docker-томе. Для удаления демонстрационных данных выполните `docker compose down -v`. Проверочный скрипт использует собственный том.

## История разработки

| Pull request | Red · сценарии | Green · реализация | Refactor |
|---|---|---|---|
| [№ 1 · Правила и API](https://github.com/pydjangler/yandex-testing-compute-cloud-service/pull/1) | [b605f1a](https://github.com/pydjangler/yandex-testing-compute-cloud-service/commit/b605f1a) | [b675e78](https://github.com/pydjangler/yandex-testing-compute-cloud-service/commit/b675e78) | [226bc54](https://github.com/pydjangler/yandex-testing-compute-cloud-service/commit/226bc54) |
| [№ 2 · Интеграции и стенд](https://github.com/pydjangler/yandex-testing-compute-cloud-service/pull/2) | [c956c4c](https://github.com/pydjangler/yandex-testing-compute-cloud-service/commit/c956c4c) | [50a4a40](https://github.com/pydjangler/yandex-testing-compute-cloud-service/commit/50a4a40) | [718a64e](https://github.com/pydjangler/yandex-testing-compute-cloud-service/commit/718a64e) |

Полный SHA сданной версии опубликован в карточке релиза. В клоне его выводит команда `git rev-parse 'pr6-final^{commit}'`. [Итоговый коммит и результат проверки](https://github.com/pydjangler/yandex-testing-compute-cloud-service/releases/tag/pr6-final)

# XRoad Graph — товары как граф + чеки (PDF)

Приложение на **FastAPI (REST) + Neo4j**, где товары представлены графом:
- товар может **включать подпозиции** (`INCLUDES`)
- у товара могут быть **аналоги** (`SIMILAR_TO`)
- можно собирать **чеки** (`Receipt` + `HAS_ITEM`) и генерировать **PDF**

## Swagger / OpenAPI

- Swagger UI: `http://localhost:8000/docs`
- OpenAPI JSON: `http://localhost:8000/openapi.json`

## Быстрые примеры запросов (REST)

### Получить список товаров

```bash
curl -s "http://127.0.0.1:8000/api/products?limit=10&offset=0"
```

### Добавить товар

```bash
curl -s "http://127.0.0.1:8000/api/products" \
  -H "Content-Type: application/json" \
  -d '{"name":"Теннисный мяч","unit_price":25000,"currency":"RUB","category":"equipment"}'
```

## Быстрый старт

### 1) Запуск Neo4j

```bash
docker compose up -d
```

Neo4j Browser будет доступен на `http://localhost:7474`, Bolt на `bolt://localhost:7687`.

### 2) Переменные окружения

Из-за ограничений среды разработки этот репозиторий содержит шаблон **`env.example`** (вместо `.env.example`).

Скопируйте его в `.env` и при необходимости измените пароль:

```bash
cp env.example .env
```

### 3) Установка зависимостей

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 4) Сиды (пример: теннисный корт + подпозиции)

```bash
python seed.py
```

### 5) Запуск API

```bash
uvicorn app.main:app --reload
```

- Swagger: `http://localhost:8000/docs`
- Healthcheck: `http://localhost:8000/health`
- PDF: `GET /api/receipts/{receipt_id}/pdf`

## Модель данных (Neo4j)

### Узлы

- **`Product`**: `id`, `name`, `description`, `unit_price`, `currency`, `category`, `sku`, `created_at`, `updated_at`
- **`Receipt`**: `id`, `number`, `created_at`, `status`, `notes`, `total_amount`, `currency`

### Связи

- **`(Product)-[:INCLUDES {quantity, is_optional}]->(Product)`** — подпозиции/комплектация
- **`(Product)-[:SIMILAR_TO {relevance_score}]->(Product)`** — аналоги (создаём в обе стороны)
- **`(Receipt)-[:HAS_ITEM {quantity, unit_price, subtotal}]->(Product)`** — позиции чека

## Деньги и расчёт стоимости

- `unit_price`, `subtotal`, `total_amount` хранятся в **минорных единицах** (для RUB — **копейки**).
- Стоимость “пакета/позиции с подпозициями” считается **рекурсивно** по `INCLUDES` (с учётом `quantity`).

## Примеры REST

### Создать товар

```bash
curl -s "http://127.0.0.1:8000/api/products" \
  -H "Content-Type: application/json" \
  -d '{"name":"Теннисный корт","unit_price":500000,"currency":"RUB","category":"court"}'
```

### Список товаров (для выбора подпозиций)

```bash
curl -s "http://127.0.0.1:8000/api/products?search=%D0%BA%D0%BE%D1%80%D1%82&limit=20&offset=0"
```

### Привязать подпозицию

```bash
curl -s "http://127.0.0.1:8000/api/products/PARENT_UUID/sub-products" \
  -H "Content-Type: application/json" \
  -d '{"child_id":"CHILD_UUID","quantity":2,"is_optional":false}'
```

### Посмотреть товар с подпозициями и аналогами

```bash
curl -s "http://127.0.0.1:8000/api/products/PRODUCT_UUID/details"
```

### Создать чек

```bash
curl -s "http://127.0.0.1:8000/api/receipts" \
  -H "Content-Type: application/json" \
  -d '{"items":[{"product_id":"PRODUCT_UUID","quantity":1}],"notes":"Оплата аренды","currency":"RUB"}'
```

### PDF чека

Скачивание PDF:

```bash
curl -o receipt.pdf "http://localhost:8000/api/receipts/RECEIPT_UUID/pdf"
```

## Примечание про WeasyPrint

WeasyPrint иногда требует системные библиотеки (cairo/pango). Если установка падает — поставьте их через пакетный менеджер вашей ОС, затем повторите `pip install -r requirements.txt`.


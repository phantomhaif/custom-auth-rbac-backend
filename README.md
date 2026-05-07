# Custom Auth & Authorization Backend

Backend-приложение с **собственной** системой аутентификации и авторизации.
Реализовано на Django + DRF, но **без** использования встроенных средств:
не подключаются `django.contrib.auth`, `django.contrib.sessions`, нет
`AuthenticationMiddleware`, нет `IsAuthenticated`/`DjangoModelPermissions`,
нет SimpleJWT. Аутентификация и авторизация полностью реализованы вручную.

## Технологии

- **Python 3.10+**
- **Django 4.2+** — только ORM, маршрутизация, middleware-инфраструктура
- **DRF** — для сериализации и view-декораторов (без auth/permission classes)
- **bcrypt** — хеширование паролей
- **PyJWT** — выпуск/проверка JWT-токенов
- **SQLite** по умолчанию (легко переключается на Postgres — см. `settings.py`)

## Запуск

```bash
python -m venv .venv
# Windows:  .venv\Scripts\activate
# Linux:    source .venv/bin/activate
pip install -r requirements.txt

python manage.py makemigrations accounts permissions_app
python manage.py migrate
python manage.py seed              # тестовые данные
python manage.py runserver
```

## Демо-аккаунты (созданы скриптом seed)

| email                 | пароль         | роль    |
|-----------------------|----------------|---------|
| admin@example.com     | admin12345     | admin   |
| manager@example.com   | manager12345   | manager |
| alice@example.com     | alice12345     | user    |
| bob@example.com       | bob12345       | user    |
| guest@example.com     | guest12345     | guest   |

---

## Архитектура аутентификации

Поток login → запрос:

```
POST /api/auth/login            client                            server
     {email, password}    ───────────────────►  email/pwd → bcrypt.checkpw
                                                ├─ создать запись Session
                                                │  (jti = UUID, expires_at)
                                                └─ выпустить JWT с payload:
                                                   {sub: user.id, jti, exp}
                            ◄───────────────────  {access_token, expires_at, user}

GET /api/products
Authorization: Bearer <jwt>  ──►  middleware.JWTAuthenticationMiddleware:
                                  ├─ декодирует JWT (PyJWT, HS256)
                                  ├─ ищет Session по jti, проверяет is_active
                                  ├─ проверяет user.is_active
                                  └─ присваивает request.user
                                  далее view проверяет права
```

### Что делает каждый компонент

| Файл                                    | Назначение                                    |
|-----------------------------------------|------------------------------------------------|
| `accounts/auth_utils.py`                | `hash_password`, `verify_password` (bcrypt); `issue_access_token`, `decode_access_token` (PyJWT) |
| `accounts/middleware.py`                | Чтение `Authorization`, валидация JWT и Session, `request.user = ...` |
| `accounts/models.py`                    | `User` (без AbstractUser), `Session` (хранит JWT `jti` для revoke) |
| `accounts/views.py`                     | register, login, logout, me, delete_me        |
| `permissions_app/permissions.py`        | `check_permission(user, element, action)`, декоратор `require_permission` |
| `permissions_app/views.py`              | Admin API: CRUD по ролям, ресурсам, правилам  |
| `business/views.py`                     | Mock-views для бизнес-объектов (products/orders/shops) |

### Logout

JWT сам по себе stateless — мы добавляем таблицу `sessions`, в которой по
`jti` хранится статус. Logout делает `is_active=False`, и middleware начинает
отвергать токен ещё до его истечения.

### Soft-delete

`DELETE /api/auth/me/delete` ставит `User.is_active=False` и переводит все
сессии пользователя в `is_active=False`. Login с этим email возвращает
`401 Invalid email or password` (не раскрываем сам факт мягкого удаления).

---

## Архитектура авторизации (RBAC)

Три таблицы:

### `roles`
| поле       | тип          |
|------------|--------------|
| id         | bigint PK    |
| name       | varchar(64) UNIQUE — `admin`, `manager`, `user`, `guest` |
| description| varchar(255) |
| created_at | timestamp    |

### `business_elements`
Ресурсы, к которым контролируется доступ. Имя совпадает с тем, что используется
во view (`products`, `orders`, `shops`, `users`, `access_rules`).

| поле       | тип          |
|------------|--------------|
| id         | bigint PK    |
| name       | varchar(64) UNIQUE |
| description| varchar(255) |

### `access_roles_rules`
Для пары (роль, ресурс) — что роль может делать.

| поле                   | тип   | описание                                    |
|------------------------|-------|---------------------------------------------|
| id                     | PK    |                                             |
| role_id                | FK    |                                             |
| element_id             | FK    |                                             |
| read_permission        | bool  | читать **свои** записи                      |
| read_all_permission    | bool  | читать **все** записи                       |
| create_permission      | bool  | создавать                                   |
| update_permission      | bool  | редактировать **свои**                      |
| update_all_permission  | bool  | редактировать **любые**                     |
| delete_permission      | bool  | удалять **свои**                            |
| delete_all_permission  | bool  | удалять **любые**                           |

UNIQUE (`role_id`, `element_id`).

### Концепция «своё / всё»

Каждый бизнес-объект имеет поле `owner_id`, ссылающееся на `user.id`. При
запросе проверяется `check_permission(user, element, action)`, который
возвращает:

- `"all"` — у роли установлен `*_all_permission` → доступ ко всем записям
- `"own"` — установлен только базовый `*_permission` → доступ только если
  `record.owner_id == user.id` (иначе **403**, не 404 — соответствует ТЗ)
- `"denied"` — права нет → **403**

Ответы:

- Аутентификации нет / токен невалиден / сессия отозвана → **401**
- Аутентифицирован, но прав не хватает → **403**

### Поведение seed-данных

| Роль      | products       | orders         | shops          | users          | access_rules |
|-----------|----------------|----------------|----------------|----------------|--------------|
| admin     | full (all)     | full (all)     | full (all)     | full (all)     | full (all)   |
| manager   | full (all)     | full (all)     | full (all)     | read all       | —            |
| user      | CRUD own       | CRUD own       | read own       | —              | —            |
| guest     | read all       | —              | read all       | —              | —            |

---

## API

### Аутентификация

| метод  | путь                       | назначение                              |
|--------|----------------------------|------------------------------------------|
| POST   | `/api/auth/register`       | Регистрация (имя, фамилия, отчество, email, password, password_repeat) |
| POST   | `/api/auth/login`          | Возвращает `{access_token, expires_at, user}` |
| POST   | `/api/auth/logout`         | Отзывает текущий JWT (требует Bearer)   |
| GET    | `/api/auth/me`             | Получить свой профиль                    |
| PATCH  | `/api/auth/me`             | Обновить first/last/patronymic/password  |
| DELETE | `/api/auth/me/delete`      | Soft-delete: is_active=False + logout    |

Все запросы (кроме register/login) требуют заголовок `Authorization: Bearer <token>`.

### Admin API (управление правилами)

Доступно роли с `update_all_permission` на `access_rules` (по умолчанию `admin`).
GET-операции допускаются роли с `read_permission`/`read_all_permission` на `access_rules`.

| метод  | путь                          | назначение                |
|--------|-------------------------------|----------------------------|
| GET/POST           | `/api/admin/roles`         | список / создать роль       |
| GET/PATCH/DELETE   | `/api/admin/roles/<id>`    | детали / обновить / удалить |
| GET/POST           | `/api/admin/elements`      | бизнес-ресурсы              |
| GET/PATCH/DELETE   | `/api/admin/elements/<id>` |                             |
| GET/POST           | `/api/admin/rules`         | правила доступа             |
| GET/PATCH/DELETE   | `/api/admin/rules/<id>`    |                             |

### Mock business endpoints

| метод  | путь                  |
|--------|-----------------------|
| GET/POST           | `/api/products`            |
| GET/PATCH/DELETE   | `/api/products/<id>`       |
| GET/POST           | `/api/orders`              |
| GET/PATCH/DELETE   | `/api/orders/<id>`         |
| GET/POST           | `/api/shops`               |
| GET/PATCH/DELETE   | `/api/shops/<id>`          |

Хранилище — in-memory словарь (по ТЗ: «Таблицы в БД создавать не требуется»).

---

## Примеры запросов (curl)

```bash
# 1. Регистрация
curl -X POST http://localhost:8000/api/auth/register \
  -H "Content-Type: application/json" \
  -d '{"first_name":"Иван","last_name":"Иванов","patronymic":"Иванович",
       "email":"ivan@example.com","password":"qwerty123","password_repeat":"qwerty123"}'

# 2. Логин
TOKEN=$(curl -s -X POST http://localhost:8000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"alice@example.com","password":"alice12345"}' \
  | python -c "import json,sys;print(json.load(sys.stdin)['access_token'])")

# 3. Аутентифицированный запрос
curl http://localhost:8000/api/auth/me -H "Authorization: Bearer $TOKEN"

# 4. Свои продукты (alice — id=2; видит только записи c owner_id=2)
curl http://localhost:8000/api/products -H "Authorization: Bearer $TOKEN"

# 5. Чужой продукт → 403
curl -i http://localhost:8000/api/products/4 -H "Authorization: Bearer $TOKEN"

# 6. Без токена → 401
curl -i http://localhost:8000/api/products

# 7. Администратор меняет правило
ADMIN=$(curl -s -X POST http://localhost:8000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"admin@example.com","password":"admin12345"}' \
  | python -c "import json,sys;print(json.load(sys.stdin)['access_token'])")

curl http://localhost:8000/api/admin/rules -H "Authorization: Bearer $ADMIN"

# Logout
curl -X POST http://localhost:8000/api/auth/logout -H "Authorization: Bearer $TOKEN"
```

---

## Что сделано / чего нет

Сделано:

- собственный `User` (без AbstractUser/AbstractBaseUser);
- bcrypt-хеширование паролей;
- JWT (HS256, exp + jti) и таблица `sessions` для логаута;
- кастомный middleware, заполняющий `request.user`;
- RBAC из трёх таблиц + декоратор `require_permission` с режимом «own/all»;
- 401 на отсутствие/невалидность токена, 403 на запрет;
- mock business-views для products/orders/shops;
- admin API CRUD по rules/roles/elements;
- soft-delete пользователя;
- seed-команда с готовой матрицей прав.

Намеренно не делалось:

- refresh-токены (для теста достаточно одного access);
- rate-limiting и блокировка по неудачным попыткам;
- email-верификация;
- административный UI.

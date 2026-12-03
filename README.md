# LosPlatform

Веб-приложение **LosPlatform**, разворачиваемое на сервере с использованием Docker, FastAPI и Nginx.

---

## 📋 Требования

Перед началом развертывания на сервере должны быть установлены:

* Git
* Docker
* Docker Compose
* Nginx

Если Nginx ещё не установлен, инструкция по его установке приведена ниже.

---

# 🚀 Развертывание проекта

## 1. Клонирование проекта

Склонируйте проект из Git-репозитория:

```bash
git clone <URL_РЕПОЗИТОРИЯ>
```

После клонирования перейдите в директорию проекта:

```bash
cd losplatform
```

---

## 2. Создание директории `uploads`

При первом запуске проекта необходимо создать в корневой директории проекта папку `uploads`.

Создайте директорию:

```bash
mkdir uploads
```

В результате структура проекта должна содержать:

```text
losplatform/
├── uploads/
├── .env
├── docker-compose.yml
├── ...
```

> **Важно:** директория `uploads` используется проектом для хранения загружаемых файлов. Её необходимо создать **до первого запуска Docker-контейнеров**.

---

## 3. Установка и запуск Docker

Если Docker ещё не установлен, установите его на сервер.

Проверьте наличие Docker:

```bash
docker --version
```

При необходимости запустите Docker:

```bash
sudo systemctl start docker
```

Добавьте Docker в автозапуск:

```bash
sudo systemctl enable docker
```

Проверьте статус Docker:

```bash
sudo systemctl status docker
```

---

## 4. Настройка переменных окружения

В корневой директории проекта создайте файл `.env`:

```bash
sudo touch .env
```

Откройте файл для редактирования:

```bash
sudo vim .env
```

Заполните файл необходимыми переменными окружения.

Пример:

```env
DATABASE_URL=...
SECRET_KEY=...
```

> **Важно:** конкретный набор переменных окружения зависит от конфигурации проекта. Используйте актуальные значения для подключения к базе данных, секретных ключей и других необходимых параметров.

---

# 🌐 Установка и настройка Nginx

Nginx используется как reverse proxy между внешними HTTP-запросами и FastAPI-приложением, работающим внутри Docker-контейнера.

Схема работы:

```text
Пользователь
     │
     │ HTTP :80
     ▼
   Nginx
     │
     │ proxy_pass
     ▼
127.0.0.1:8008
     │
     ▼
FastAPI / Docker
```

---

## 5. Установка Nginx

Проверьте, установлен ли Nginx:

```bash
nginx -v
```

Если Nginx не установлен, установите его.

Для Ubuntu/Debian:

```bash
sudo apt update
sudo apt install nginx -y
```

После установки запустите Nginx:

```bash
sudo systemctl start nginx
```

Добавьте Nginx в автозапуск:

```bash
sudo systemctl enable nginx
```

Проверьте статус:

```bash
sudo systemctl status nginx
```

---

## 6. Создание конфигурации Nginx

Стандартное расположение конфигурационных файлов Nginx на Ubuntu/Debian:

```text
/etc/nginx/
├── nginx.conf
├── sites-available/
└── sites-enabled/
```

Для проекта создайте отдельный конфигурационный файл:

```text
/etc/nginx/sites-available/losplatform
```

Создайте и откройте файл:

```bash
sudo vim /etc/nginx/sites-available/losplatform
```

Добавьте следующую конфигурацию:

```nginx
server {
    listen 80;
    server_name losplatform.ru;

    location / {
        proxy_pass http://127.0.0.1:8008;

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }

    client_max_body_size 1g;
}
```

> **Важно:** если проект должен работать также на `www.losplatform.ru`, можно указать оба домена:
>
> ```nginx
> server_name losplatform.ru www.losplatform.ru;
> ```

Также убедитесь, что порт `8008` соответствует порту, на котором приложение доступно на сервере.

---

## 7. Активация конфигурации Nginx

После создания конфигурации необходимо создать символическую ссылку на неё в `sites-enabled`:

```bash
sudo ln -s /etc/nginx/sites-available/losplatform /etc/nginx/sites-enabled/losplatform
```

Проверить созданную ссылку:

```bash
ls -la /etc/nginx/sites-enabled/
```

---

## 8. Проверка конфигурации Nginx

Перед перезапуском Nginx обязательно проверьте конфигурацию:

```bash
sudo nginx -t
```

При успешной проверке появится сообщение:

```text
syntax is ok
test is successful
```

Если проверка прошла успешно, перезапустите Nginx:

```bash
sudo systemctl restart nginx
```

После этого проверьте статус:

```bash
sudo systemctl status nginx
```

---

# 🐳 Запуск Docker-контейнеров

## 9. Запуск контейнеров проекта

Перейдите в директорию проекта:

```bash
cd losplatform
```

Запустите Docker-контейнеры:

```bash
docker compose up -d
```

Проверьте запущенные контейнеры:

```bash
docker ps
```

В списке должен присутствовать контейнер:

```text
losplatform_fastapi
```

---

## 10. Проверка логов FastAPI

Для просмотра логов контейнера:

```bash
docker logs losplatform_fastapi
```

Для просмотра логов в режиме реального времени:

```bash
docker logs -f losplatform_fastapi
```

---

# 🔧 Работа с контейнером FastAPI

## 11. Вход в контейнер

Для выполнения команд внутри контейнера FastAPI:

```bash
docker exec -it losplatform_fastapi bash
```

После выполнения команды вы окажетесь внутри контейнера.

---

# 🌱 Запуск сидов

## 12. Выполнение сидов

Находясь внутри контейнера FastAPI, выполните:

```bash
uv run -m app.seeds.run
```

Сиды выполняются последовательно.

### Порядок выполнения

```text
Роли
  ↓
Администратор
  ↓
Страницы
  ↓
Настройки
```

### 1. Роли

Создаются базовые роли:

* `admin`
* `user`

### 2. Администратор

Создаётся пользователь с правами администратора.

### 3. Страницы

Создаются системные страницы, необходимые для работы проекта.

### 4. Настройки

Создаются базовые настройки проекта.

После успешного выполнения сидов в консоли появится сообщение о завершении выполнения операции.

---

# 🔍 Проверка работы проекта

После запуска Docker-контейнеров и настройки Nginx необходимо проверить доступность приложения.

Откройте в браузере:

```text
https://losplatform.ru
```

Если домен ещё не настроен, можно проверить приложение непосредственно по IP-адресу сервера.

При этом DNS-запись домена должна указывать на IP-адрес сервера.

---

# 🔄 Управление проектом

## Перезапуск контейнеров

```bash
docker compose restart
```

---

## Остановка контейнеров

```bash
docker compose down
```

---

## Пересоздание контейнеров

Если необходимо полностью пересоздать контейнеры:

```bash
docker compose down
docker compose up -d
```

---

## Просмотр контейнеров

```bash
docker ps
```

---

## Просмотр всех контейнеров

```bash
docker ps -a
```

---

## Просмотр логов FastAPI

```bash
docker logs losplatform_fastapi
```

---

## Просмотр логов Nginx

Основные логи Nginx находятся по следующим путям:

```text
/var/log/nginx/access.log
/var/log/nginx/error.log
```

Просмотр ошибок:

```bash
sudo tail -f /var/log/nginx/error.log
```

Просмотр входящих запросов:

```bash
sudo tail -f /var/log/nginx/access.log
```

---

# 📌 Полная последовательность команд

Ниже приведена краткая последовательность команд для первичного развертывания проекта.

```bash
# 1. Клонирование проекта
git clone <URL_РЕПОЗИТОРИЯ>

# 2. Переход в директорию проекта
cd losplatform

# 3. Создание директории для загружаемых файлов
mkdir uploads

# 4. Создание .env
sudo touch .env

# 5. Редактирование .env
sudo vim .env

# 6. Запуск Docker
sudo systemctl start docker

# 7. Установка Nginx (если не установлен)
sudo apt update
sudo apt install nginx -y

# 8. Запуск Nginx
sudo systemctl start nginx

# 9. Добавление Nginx в автозапуск
sudo systemctl enable nginx

# 10. Запуск контейнеров
docker compose up -d

# 11. Проверка контейнеров
docker ps

# 12. Создание конфигурации Nginx
sudo vim /etc/nginx/sites-available/losplatform

# 13. Активация конфигурации
sudo ln -s /etc/nginx/sites-available/losplatform /etc/nginx/sites-enabled/losplatform

# 14. Проверка конфигурации Nginx
sudo nginx -t

# 15. Перезапуск Nginx
sudo systemctl restart nginx

# 16. Вход в контейнер FastAPI
docker exec -it losplatform_fastapi bash

# 17. Запуск сидов
uv run -m app.seeds.run
```

---

# ⚠️ Важные замечания

## `.env`

Файл `.env` содержит конфиденциальные данные и **не должен добавляться в Git-репозиторий**.

Убедитесь, что `.env` добавлен в `.gitignore`:

```gitignore
.env
```

---

## Директория `uploads`

Директория `uploads` должна быть создана в корне проекта при первом развертывании:

```bash
mkdir uploads
```

Не удаляйте эту директорию, если она используется для хранения загруженных пользователями файлов.

---

## Nginx

После каждого изменения конфигурации Nginx необходимо проверять её:

```bash
sudo nginx -t
```

И только после успешной проверки перезапускать Nginx:

```bash
sudo systemctl restart nginx
```

---

## Docker

Если приложение не открывается, сначала проверьте запущенные контейнеры:

```bash
docker ps
```

Затем логи FastAPI:

```bash
docker logs losplatform_fastapi
```

И логи Nginx:

```bash
sudo tail -f /var/log/nginx/error.log
```

---

## Порт приложения

В конфигурации Nginx указан:

```nginx
proxy_pass http://127.0.0.1:8008;
```

Поэтому Docker-контейнер должен публиковать приложение на порт `8008` сервера.

Если в `docker-compose.yml` используется другой порт, значение `proxy_pass` необходимо изменить соответствующим образом.

---

# ✅ Результат

После выполнения инструкции:

* проект будет склонирован на сервер;
* директория `uploads` будет создана;
* Docker будет установлен и запущен;
* файл `.env` будет настроен;
* Docker-контейнеры проекта будут запущены;
* FastAPI будет доступен через Nginx;
* Nginx будет настроен как reverse proxy;
* необходимые роли, администратор, страницы и настройки будут созданы через сиды;
* проект будет готов к дальнейшей настройке и эксплуатации.

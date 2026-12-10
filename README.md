# 沙画展台工作台

## 本机运行

在本目录使用 Python 3.11。日常示例按 3 字节装带，签一张展卡并跑两幕，重新运行可以查到相同播放记录。

```bash
export PYTHONPATH="$PWD/src" PYTHONDONTWRITEBYTECODE=1
python -m unittest discover -s tests -v
python -m sandglass demo
python -m sandglass bench --rounds 80 --strokes 31
python -m sandglass fuzz --trials 100 --seed 23
```

`bench` 输出源字节吞吐、每次解带 p95、Python 分配峰值。`fuzz` 对比随机分块及封带缺字节时的记录和出错位置。

## 陈列沙画

`--shelf` 指定存放捕获带、排版和放映进度的目录。`ingest` 收文件，`at-desk` 输入操作名及其 JSON 参数数组。

```bash
python -m sandglass ingest rehearsal fixtures/intro.sa1 --block 1
python -m sandglass at-desk scan '["rehearsal"]'
python -m sandglass at-desk frame-source '["rehearsal", "落砂"]'
python -m sandglass at-desk history '["glass", 0, 10]'
```

协议与接口见 [操作契约](docs/SPEC.md)，持久化和职责见 [工作台设计](docs/DESIGN.md)。[展台手册](docs/GALLERY.md) 列出剪辑、容量预估与展卡上屏流程。

## HTTP 展台

```bash
python -m sandglass serve
curl -fsS http://127.0.0.1:19140/healthz
curl -fsS http://127.0.0.1:19140/routes
curl -fsS http://127.0.0.1:19140/api/panel -H 'Content-Type: application/json' -d '["glass"]'
```

业务接口使用 `POST /api/操作名`，请求参数和返回结构与 `at-desk` 一致。用同一路径启动 `demo` 可提前登记 `glass` 和展卡。

## Compose 部署

```bash
docker compose up --build -d
docker compose exec app python -m sandglass --shelf /state demo
curl -fsS http://127.0.0.1:19140/healthz
docker compose down
```

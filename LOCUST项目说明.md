# Locust 项目说明

本文档说明当前 `PycharmProjects_Ai_locust` 项目的目录结构、配置方式、运行入口、Excel 用例格式和维护约定。当前项目是一组 **Locust HTTP 接口压测脚本**，不是后端服务，也不是可发布 Python 包。

---

## 1. 项目定位

项目用于对小程序相关接口做压测和业务响应断言，主要包含三类入口：

- 基础接口压测：`locust/locustfile.py`
- 直播红包接口压测：`locust/locustfileLiveRedpacket.py`
- Excel 数据驱动压测：`locust/locust2/locustfile.py`

所有入口都通过 Locust Web 控制台配置并发用户数、启动速率和目标 Host。Token、接口路径、红包业务参数、企业微信通知配置均从环境变量或根目录 `config.ini` 读取。

---

## 2. 目录结构

```text
.
├── config.ini                         # 运行配置：Token、接口路径、红包参数、通知参数
├── requirements.txt                   # Python 第三方依赖
├── LOCUST项目说明.md                  # 当前说明文档
└── locust/
    ├── datapreparation.py             # 共享配置与 Token 读取工具
    ├── locustfile.py                  # 基础接口压测入口
    ├── locustfileLiveRedpacket.py     # 直播红包接口压测入口
    ├── testApi.py                     # 红包接口公共请求与断言封装
    └── locust2/
        ├── Interfacedocument.xlsx     # Excel 数据驱动接口用例
        └── locustfile.py              # Excel 数据驱动压测入口
```

---

## 3. 配置说明

### 3.1 Token 配置

Token 来源优先级：

1. 环境变量 `MYBD_LOCUST_TOKENS`
2. `config.ini` 的 `[tokens] values`
3. 环境变量 `MYBD_LOCUST_DEFAULT_TOKEN`
4. `config.ini` 的 `[tokens] default_token`

示例：

```ini
[tokens]
values = token1,token2,token3
default_token =
```

如果没有配置 Token，脚本会主动报错，避免使用空 Token 得到无效压测结果。

### 3.2 基础接口配置

`locust/locustfile.py` 使用 `[basic]` 配置段：

```ini
[basic]
notice_path = /zveren/user/notice/unReadNum
recommend_path = /zveren/homepage/getRecommendColumnList
user_detail_path = /user/findExById
```

### 3.3 红包接口配置

`locust/locustfileLiveRedpacket.py` 和 `locust/testApi.py` 使用 `[redpacket]` 配置段：

```ini
[redpacket]
path = /zveren/content/interaction/openRedpack
id = 7181
code = 9bb7f1be4a8152d6
business_id = 2436433
business_type = 201
```

其中 `id`、`code`、`business_id` 与具体红包活动强相关，压测前需要确认仍然有效。

### 3.4 企业微信通知配置

`locust/locust2/locustfile.py` 中的 `SendMessage` 使用 `[wechat]` 配置段：

```ini
[wechat]
webhook_url =
mentioned_mobiles =
```

也可以通过环境变量配置：

- `MYBD_WECHAT_WEBHOOK_URL`
- `MYBD_WECHAT_MENTIONED_MOBILES`

---

## 4. 文件与方法说明

### 4.1 `locust/datapreparation.py`

- `_load_config()`：读取根目录 `config.ini`。
- `get_config_value()`：按“环境变量优先、配置文件其次、默认值兜底”的顺序读取字符串配置。
- `get_config_int()`：读取整数配置，并在配置非法时抛出明确异常。
- `_split_values()`：拆分逗号或换行分隔的配置值。
- `DataProvider.token_list()`：读取 Token 列表并随机返回一个 Token。
- `DataProvider.data1()`：历史预留方法，无实际逻辑。
- `data`：兼容旧脚本类名，继承 `DataProvider`。

### 4.2 `locust/locustfile.py`

- `token_body()`：构造通用 Token 请求体。
- `post_json()`：发送 POST 请求，并根据响应 JSON 中的 `code` 判断成功或失败。
- `TestApi.start_step()`：用户启动时请求未读通知数量接口。
- `TestApi.stop_step()`：用户停止时请求用户详情接口。
- `TestApi.weight_a()`：常规任务 A，请求推荐栏目列表接口。
- `TestApi.weight_b()`：常规任务 B，请求未读通知数量接口。
- `UserBehavior`：Locust 任务调度层。
- `WebsiteUser`：Locust 虚拟用户入口类。

### 4.3 `locust/locustfileLiveRedpacket.py`

- `redpacket_path()`：读取红包接口路径。
- `redpacket_body()`：构造红包接口请求体。
- `post_redpacket()`：发送红包接口请求，并根据业务 `code` 标记成功或失败。
- `TestApi.start_step()`：用户启动时请求红包接口。
- `TestApi.stop_step()`：用户停止钩子，当前不发请求。
- `TestApi.weight_a()` / `TestApi.weight_b()`：常规红包压测任务。
- `UserBehavior`：按权重调度红包任务。
- `WebsiteUser`：Locust 虚拟用户入口类。

### 4.4 `locust/testApi.py`

- `redpacket_path()`：读取红包接口路径。
- `redpacket_body()`：构造红包接口请求体。
- `PublicMethod.assert_response()`：解析响应 JSON，并按业务 `code` 断言。
- `TestApi.start_step()`：压测开始时请求红包接口并打印开始时间。
- `TestApi.stop_step()`：压测结束时请求红包接口并打印结束时间。
- `TestApi.weight_a()` / `TestApi.weight_b()`：红包接口常规任务。

该文件保留 `publicmethod`、`testapi`、`Assert`、`startSetp` 等旧名称，方便历史脚本继续引用。

### 4.5 `locust/locust2/locustfile.py`

- `load_config()`：读取根目录 `config.ini`。
- `config_value()`：按环境变量、配置文件、默认值的优先级读取配置。
- `split_values()`：拆分多值配置。
- `TokenProvider.random_token()`：从配置 Token 池中随机取 Token。
- `parse_mapping()`：用 `ast.literal_eval()` 解析 Excel 中的 Header/Body 字典文本。
- `ExcelCaseLoader.cases()`：首次读取并缓存 Excel 用例。
- `ExcelCaseLoader.cases_for()`：按 `start`、`stop`、`a`、`b` 分组筛选用例。
- `PublicMethod.assert_response()`：按 Excel 中配置的 jsonpath 和期望值断言响应。
- `TestApi.run_cases()`：执行指定分组的 Excel 用例。
- `TestApi.start_step()`：执行 `weight=start` 的用例。
- `TestApi.stop_step()`：执行 `weight=stop` 的用例。
- `TestApi.weight_a()`：执行非 `start/stop/b` 的普通用例。
- `TestApi.weight_b()`：执行 `weight=b` 的用例。
- `SendMessage.send_enterprise_wechat()`：发送企业微信通知。

---

## 5. Excel 用例格式

`locust/locust2/Interfacedocument.xlsx` 默认读取第一个 Sheet，从第 2 行开始读取数据。列顺序如下：

| 列序号 | 字段 | 说明 |
|---|---|---|
| 0 | weight | 用例分组：`start`、`stop`、`b`，其它值归入 A 组 |
| 1 | path | 接口路径，例如 `/zveren/user/notice/unReadNum` |
| 2 | header | 请求头字典文本，例如 `{"Content-Type": "application/json"}` |
| 3 | body | 请求体字典文本，脚本会自动补充 `token` |
| 4 | code | 响应断言 jsonpath，例如 `$.code` |
| 5 | assertion | 期望值，例如 `00000` |

Header 和 Body 通过 `ast.literal_eval()` 解析，必须是可信的字典文本。后续如需进一步增强安全性，建议迁移为严格 JSON 格式。

---

## 6. 运行方式

### 6.1 安装依赖

```bash
pip install -r requirements.txt
```

### 6.2 运行基础接口压测

```bash
cd locust
locust -f locustfile.py
```

### 6.3 运行红包接口压测

```bash
cd locust
locust -f locustfileLiveRedpacket.py
```

### 6.4 运行 Excel 数据驱动压测

```bash
cd locust/locust2
locust -f locustfile.py
```

启动后访问：

```text
http://localhost:8089
```

在 Locust 页面中填写目标 Host、并发用户数和启动速率。

---

## 7. 维护注意事项

- 不要把真实 Token、Webhook Key、手机号等敏感数据提交到公开仓库。
- 新增业务场景时，优先通过配置或 Excel 增加用例；只有逻辑差异明显时再新增 Python 入口。
- 使用 `catch_response=True` 的请求必须显式调用 `response.success()` 或 `response.failure()`。
- Excel 用例会缓存读取；修改 Excel 后需要重启 Locust 进程才能生效。
- `xlrd` 必须固定为 `1.2.0`，因为 2.x 不支持读取 `.xlsx` 文件。

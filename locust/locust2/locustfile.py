"""
Excel 数据驱动 Locust 压测入口。

运行目录：locust/locust2/
启动命令：locust -f locustfile.py

该脚本从 Interfacedocument.xlsx 读取接口路径、请求头、请求体、
断言 jsonpath 和期望值。Excel 文件只在首次执行时加载一次，
避免压测过程中反复读取本地文件影响结果。
"""

from ast import literal_eval
from configparser import ConfigParser
from pathlib import Path
from random import choice
import json
import logging
import os

import jsonpath
from locust import FastHttpUser, TaskSet
import requests
import urllib3
import xlrd


LOGGER = logging.getLogger(__name__)
PROJECT_ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = PROJECT_ROOT / "config.ini"
EXCEL_PATH = Path(__file__).resolve().parent / "Interfacedocument.xlsx"
EXPECTED_CODE = "00000"


def load_config():
    """读取项目根目录 config.ini。"""
    parser = ConfigParser()
    parser.read(CONFIG_PATH, encoding="utf-8")
    return parser


def config_value(section, option, default="", env_name=None):
    """
    按优先级读取配置值。

    优先读取环境变量；环境变量为空时读取 config.ini；
    两处都没有配置时返回 default。
    """
    if env_name:
        env_value = os.getenv(env_name)
        if env_value not in (None, ""):
            return env_value

    parser = load_config()
    if parser.has_option(section, option):
        value = parser.get(section, option).strip()
        if value:
            return value
    return default


def split_values(raw_value):
    """将逗号或换行分隔的配置值拆成列表。"""
    if not raw_value:
        return []
    values = raw_value.replace("\n", ",").split(",")
    return [value.strip() for value in values if value.strip()]


class TokenProvider:
    """为 Excel 数据驱动压测提供随机 Token。"""

    _tokens = None

    @classmethod
    def random_token(cls):
        """
        从配置中读取 Token 列表并随机返回一个。

        Token 来源优先级：
        1. 环境变量 MYBD_LOCUST_TOKENS
        2. config.ini 的 [tokens] values
        3. 环境变量 MYBD_LOCUST_DEFAULT_TOKEN
        4. config.ini 的 [tokens] default_token
        """
        if cls._tokens is None:
            raw_tokens = config_value("tokens", "values", "", "MYBD_LOCUST_TOKENS")
            fallback_token = config_value("tokens", "default_token", "", "MYBD_LOCUST_DEFAULT_TOKEN")
            tokens = split_values(raw_tokens)
            if fallback_token:
                tokens.append(fallback_token)
            cls._tokens = list(dict.fromkeys(tokens))

        if not cls._tokens:
            raise RuntimeError(
                "No Locust token configured. Set MYBD_LOCUST_TOKENS or "
                "configure [tokens] values in config.ini."
            )
        return choice(cls._tokens)


def parse_mapping(raw_value, field_name, path):
    """
    将 Excel 单元格中的字典文本解析为 Python dict。

    使用 ast.literal_eval 替代 eval，避免执行任意代码。
    field_name 用于错误提示，path 用于定位是哪条接口用例出错。
    """
    if raw_value in (None, ""):
        return {}
    try:
        parsed = literal_eval(str(raw_value))
    except (SyntaxError, ValueError) as exc:
        raise ValueError(f"{path} has invalid {field_name}: {raw_value!r}") from exc

    if not isinstance(parsed, dict):
        raise ValueError(f"{path} {field_name} must be a dict, got {type(parsed).__name__}")
    return parsed


class ExcelCaseLoader:
    """负责读取并缓存 Excel 接口用例。"""

    _cases = None

    @classmethod
    def cases(cls):
        """
        读取 Interfacedocument.xlsx 的首个 sheet。

        表格列顺序：
        0 weight：用例分组，支持 start、stop、b，其它值归入 A 组。
        1 path：接口路径。
        2 header：请求头字典文本。
        3 body：请求体字典文本。
        4 code：响应断言 jsonpath。
        5 assertion：期望值。
        """
        if cls._cases is None:
            workbook = xlrd.open_workbook(str(EXCEL_PATH))
            table = workbook.sheets()[0]
            cases = []
            for row_index in range(1, table.nrows):
                cases.append(
                    {
                        "weight": str(table.cell_value(row_index, 0)).strip(),
                        "path": str(table.cell_value(row_index, 1)).strip(),
                        "header": table.cell_value(row_index, 2),
                        "body": table.cell_value(row_index, 3),
                        "code": str(table.cell_value(row_index, 4)).strip() or "$.code",
                        "assertion": str(table.cell_value(row_index, 5)).strip() or EXPECTED_CODE,
                    }
                )
            cls._cases = cases
        return cls._cases

    @classmethod
    def cases_for(cls, group):
        """按任务分组返回用例，供 start/stop/weight_a/weight_b 调用。"""
        for case in cls.cases():
            weight = case["weight"]
            if group == "start" and weight == "start":
                yield case
            elif group == "stop" and weight == "stop":
                yield case
            elif group == "b" and weight == "b":
                yield case
            elif group == "a" and weight not in ("start", "stop", "b"):
                yield case


class PublicMethod:
    """Excel 数据驱动脚本的公共断言工具。"""

    def assert_response(self, response, path, code_path, expected_value):
        """
        按 Excel 中的 jsonpath 和期望值断言响应。

        响应不是 JSON、jsonpath 匹配不到、实际值不等于期望值时，
        都会显式调用 response.failure，保证 Locust 统计准确。
        """
        with response:
            try:
                payload = response.json()
            except ValueError as exc:
                response.failure(f"{path} returned non-JSON response: {exc}")
                return

            matched_values = jsonpath.jsonpath(payload, code_path)
            if not matched_values:
                response.failure(f"{path} jsonpath {code_path!r} did not match response: {payload}")
                return

            actual_value = matched_values[0]
            if str(actual_value) == str(expected_value):
                response.success()
            else:
                response.failure(f"{path} expected {expected_value}, got {actual_value}; response={payload}")

    # 兼容旧脚本中的 Assert 方法名。
    Assert = assert_response


class TestApi:
    """Excel 数据驱动压测任务集合。"""

    def run_cases(self, group):
        """执行指定分组的 Excel 用例。"""
        for case in ExcelCaseLoader.cases_for(group):
            path = case["path"]
            try:
                body = parse_mapping(case["body"], "body", path)
                body["token"] = TokenProvider.random_token()
                headers = parse_mapping(case["header"], "header", path)
                headers["Content-Type"] = "application/json"
                response = self.client.post(path, data=json.dumps(body), headers=headers, catch_response=True)
                PublicMethod().assert_response(response, path, case["code"], case["assertion"])
            except (RuntimeError, ValueError, requests.RequestException) as exc:
                LOGGER.exception("Failed to run case %s: %s", path, exc)

    def start_step(self):
        """Locust 用户启动时执行 weight 为 start 的用例。"""
        self.run_cases("start")

    def stop_step(self):
        """Locust 用户停止时执行 weight 为 stop 的用例。"""
        self.run_cases("stop")

    def weight_a(self):
        """常规压测任务 A：执行非 start/stop/b 分组的用例。"""
        self.run_cases("a")

    def weight_b(self):
        """常规压测任务 B：执行 weight 为 b 的用例。"""
        self.run_cases("b")

    # 兼容旧脚本中的拼写和方法名。
    startSetp = start_step
    stopSetp = stop_step
    weightA = weight_a
    weightB = weight_b


class UserBehavior(TaskSet):
    """Locust 任务调度层，负责按权重调度 Excel 用例分组。"""

    tasks = {TestApi.weight_a: 1, TestApi.weight_b: 2}

    def on_start(self):
        """每个虚拟用户启动时调用。"""
        TestApi.start_step(self)

    def on_stop(self):
        """每个虚拟用户停止时调用。"""
        TestApi.stop_step(self)


class WebsiteUser(FastHttpUser):
    """Locust 虚拟用户入口类。"""

    tasks = [UserBehavior]


class SendMessage:
    """企业微信通知工具，当前不在主压测流程中自动调用。"""

    def send_enterprise_wechat(self, content="失败"):
        """发送企业微信文本通知；Webhook 和手机号从配置读取。"""
        webhook_url = config_value("wechat", "webhook_url", "", "MYBD_WECHAT_WEBHOOK_URL")
        if not webhook_url:
            LOGGER.warning("Enterprise WeChat webhook is not configured; message skipped.")
            return ""

        mentioned_mobiles = split_values(
            config_value("wechat", "mentioned_mobiles", "", "MYBD_WECHAT_MENTIONED_MOBILES")
        )
        body = {
            "msgtype": "text",
            "text": {
                "content": f"失败记录：{content}，请及时查看。",
                "mentioned_mobile_list": mentioned_mobiles,
            },
        }
        urllib3.disable_warnings()
        response = requests.post(webhook_url, json=body, verify=False, timeout=10)
        response.raise_for_status()
        print(response.text)
        return response.text

    # 兼容旧脚本中的 sendenterprisewechat 方法名。
    sendenterprisewechat = send_enterprise_wechat


testapi = TestApi
publicmethod = PublicMethod
sendmessage = SendMessage

"""
基础接口压测入口。

运行目录：locust/
启动命令：locust -f locustfile.py

该脚本用于压测基础小程序接口，请求路径从 config.ini 的 [basic]
配置段读取，Token 从环境变量或 [tokens] 配置段读取。
"""

import json

import jsonpath
from locust import FastHttpUser, TaskSet, between

from datapreparation import DataProvider, get_config_value


EXPECTED_CODE = "00000"


def token_body():
    """构造只有 token 字段的通用请求体。"""
    return {"token": DataProvider.token_list()}


def post_json(task_set, path, body, expected_code=EXPECTED_CODE):
    """
    发送 JSON POST 请求，并按业务 code 判断成功或失败。

    task_set 是 Locust TaskSet 实例；path 为接口路径；body 为请求体。
    使用 catch_response=True 后必须显式调用 success/failure，
    否则业务失败可能被 Locust 统计为成功请求。
    """
    response = task_set.client.post(path, data=json.dumps(body), catch_response=True)
    with response:
        try:
            payload = response.json()
        except ValueError as exc:
            response.failure(f"{path} returned non-JSON response: {exc}")
            return

        code = jsonpath.jsonpath(payload, "$.code")
        if code and str(code[0]) == expected_code:
            response.success()
        else:
            response.failure(f"{path} expected code {expected_code}, got {payload}")


class TestApi:
    """基础接口压测任务集合，供 UserBehavior 按权重调度。"""

    def start_step(self):
        """Locust 用户启动时执行一次：请求未读通知数量接口。"""
        path = get_config_value("basic", "notice_path", "/zveren/user/notice/unReadNum")
        post_json(self, path, token_body())

    def stop_step(self):
        """Locust 用户停止时执行一次：请求用户详情接口。"""
        path = get_config_value("basic", "user_detail_path", "/user/findExById")
        post_json(self, path, token_body())

    def weight_a(self):
        """常规压测任务 A：请求推荐栏目列表接口。"""
        path = get_config_value("basic", "recommend_path", "/zveren/homepage/getRecommendColumnList")
        post_json(self, path, token_body())

    def weight_b(self):
        """常规压测任务 B：请求未读通知数量接口。"""
        path = get_config_value("basic", "notice_path", "/zveren/user/notice/unReadNum")
        post_json(self, path, token_body())

    # 兼容旧脚本中的拼写和方法名，避免外部旧引用失效。
    startSetp = start_step
    stopSetp = stop_step
    weightA = weight_a
    weightB = weight_b


testapi = TestApi


class UserBehavior(TaskSet):
    """Locust 任务调度层，负责配置任务权重和用户生命周期钩子。"""

    tasks = {TestApi.weight_a: 1, TestApi.weight_b: 2}

    def on_start(self):
        """每个虚拟用户启动时调用。"""
        TestApi.start_step(self)

    def on_stop(self):
        """每个虚拟用户停止时调用。"""
        TestApi.stop_step(self)


class WebsiteUser(FastHttpUser):
    """Locust 虚拟用户入口类，Locust 会自动发现并启动该类。"""

    tasks = [UserBehavior]
    wait_time = between(1.0, 3.0)

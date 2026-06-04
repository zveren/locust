"""
直播红包接口压测入口。

运行目录：locust/
启动命令：locust -f locustfileLiveRedpacket.py

该脚本只压测红包打开接口。红包 id、code、businessId、
businessType 等业务参数从 config.ini 的 [redpacket] 配置段读取。
"""

import json

from locust import FastHttpUser, TaskSet, between

from datapreparation import DataProvider, get_config_int, get_config_value


EXPECTED_CODE = "00000"


def redpacket_path():
    """读取红包接口路径，未配置时使用历史默认路径。"""
    return get_config_value("redpacket", "path", "/zveren/content/interaction/openRedpack")


def redpacket_body():
    """构造红包接口请求体，Token 和业务参数均从配置中读取。"""
    return {
        "token": DataProvider.token_list(),
        "id": get_config_int("redpacket", "id", 7181, "MYBD_REDPACKET_ID"),
        "code": get_config_value("redpacket", "code", "", "MYBD_REDPACKET_CODE"),
        "businessId": get_config_value("redpacket", "business_id", "2436433", "MYBD_REDPACKET_BUSINESS_ID"),
        "businessType": get_config_int("redpacket", "business_type", 201, "MYBD_REDPACKET_BUSINESS_TYPE"),
    }


def post_redpacket(task_set):
    """发送红包接口请求，并根据响应 code 标记 Locust 成功或失败。"""
    path = redpacket_path()
    response = task_set.client.post(path, data=json.dumps(redpacket_body()), catch_response=True)
    with response:
        try:
            payload = response.json()
        except ValueError as exc:
            response.failure(f"{path} returned non-JSON response: {exc}")
            return

        if str(payload.get("code")) == EXPECTED_CODE:
            response.success()
        else:
            response.failure(f"{path} expected code {EXPECTED_CODE}, got {payload}")


class TestApi:
    """红包接口压测任务集合。"""

    def start_step(self):
        """Locust 用户启动时执行一次红包接口请求。"""
        post_redpacket(self)

    def stop_step(self):
        """Locust 用户停止时的钩子；当前不需要额外请求。"""
        pass

    def weight_a(self):
        """常规压测任务 A：请求红包接口。"""
        post_redpacket(self)

    def weight_b(self):
        """常规压测任务 B：请求红包接口，保留原有权重结构。"""
        post_redpacket(self)

    # 兼容旧脚本中的拼写和方法名。
    startSetp = start_step
    stopSetp = stop_step
    weightA = weight_a
    weightB = weight_b


testapi = TestApi


class UserBehavior(TaskSet):
    """Locust 任务调度层，按权重调度红包接口请求。"""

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
    wait_time = between(1.0, 3.0)

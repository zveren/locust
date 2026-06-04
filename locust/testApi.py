"""
红包接口公共请求与断言封装。

该文件保留了历史 testapi/publicmethod 类名，方便旧版 locustfile
继续引用；新的类名使用 TestApi/PublicMethod。
"""

import json
import time

from datapreparation import DataProvider, get_config_int, get_config_value


EXPECTED_CODE = "00000"


def redpacket_path():
    """读取红包接口路径。"""
    return get_config_value("redpacket", "path", "/zveren/content/interaction/openRedpack")


def redpacket_body():
    """构造红包接口请求体。"""
    return {
        "token": DataProvider.token_list(),
        "id": get_config_int("redpacket", "id", 7181, "MYBD_REDPACKET_ID"),
        "code": get_config_value("redpacket", "code", "", "MYBD_REDPACKET_CODE"),
        "businessId": get_config_value("redpacket", "business_id", "24333", "MYBD_REDPACKET_BUSINESS_ID"),
        "businessType": get_config_int("redpacket", "business_type", 201, "MYBD_REDPACKET_BUSINESS_TYPE"),
    }


class PublicMethod:
    """公共响应断言工具。"""

    def assert_response(self, response, path, expected_code=EXPECTED_CODE):
        """解析接口响应 JSON，并用业务 code 判断请求是否成功。"""
        with response:
            try:
                payload = response.json()
            except ValueError as exc:
                response.failure(f"{path} returned non-JSON response: {exc}")
                return

            if str(payload.get("code")) == expected_code:
                response.success()
            else:
                response.failure(f"{path} expected code {expected_code}, got {payload}")

    # 兼容旧脚本中的 Assert 方法名。
    Assert = assert_response


class TestApi:
    """红包接口请求封装，供 Locust TaskSet 复用。"""

    def start_step(self):
        """压测开始时执行一次红包接口请求，并打印开始时间。"""
        print("开始运行：" + str(time.asctime(time.localtime(time.time()))))
        path = redpacket_path()
        response = self.client.post(path, data=json.dumps(redpacket_body()), catch_response=True)
        PublicMethod().assert_response(response, path)

    def stop_step(self):
        """压测结束时执行一次红包接口请求，并打印结束时间。"""
        path = redpacket_path()
        response = self.client.post(path, data=json.dumps(redpacket_body()), catch_response=True)
        PublicMethod().assert_response(response, path)
        print("结束运行：" + str(time.asctime(time.localtime(time.time()))))

    def weight_a(self):
        """常规压测任务 A：请求红包接口。"""
        path = redpacket_path()
        response = self.client.post(path, data=json.dumps(redpacket_body()), catch_response=True)
        PublicMethod().assert_response(response, path)

    def weight_b(self):
        """常规压测任务 B：请求红包接口。"""
        path = redpacket_path()
        response = self.client.post(path, data=json.dumps(redpacket_body()), catch_response=True)
        PublicMethod().assert_response(response, path)

    # 兼容旧脚本中的拼写和方法名。
    startSetp = start_step
    stopSetp = stop_step
    weightA = weight_a
    weightB = weight_b


publicmethod = PublicMethod
testapi = TestApi

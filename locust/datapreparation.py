"""
Locust 脚本共享的数据与配置读取工具。

本文件负责从环境变量和项目根目录 config.ini 中读取运行参数。
Token、Webhook 等敏感数据不再写死在源码中，避免泄露和环境切换困难。
"""

from configparser import ConfigParser
from pathlib import Path
import os
import random


PROJECT_ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = PROJECT_ROOT / "config.ini"


def _load_config():
    """读取项目根目录的 config.ini，并返回 ConfigParser 对象。"""
    parser = ConfigParser()
    parser.read(CONFIG_PATH, encoding="utf-8")
    return parser


def get_config_value(section, option, default=None, env_name=None):
    """
    按优先级读取配置值。

    优先读取环境变量 env_name；如果环境变量为空，再读取 config.ini
    中的 section.option；两处都没有配置时返回 default。
    """
    if env_name:
        env_value = os.getenv(env_name)
        if env_value not in (None, ""):
            return env_value

    parser = _load_config()
    if parser.has_option(section, option):
        value = parser.get(section, option).strip()
        if value:
            return value
    return default


def get_config_int(section, option, default, env_name=None):
    """读取整数配置，并在配置值无法转为整数时抛出明确异常。"""
    value = get_config_value(section, option, None, env_name)
    if value is None:
        return default
    try:
        return int(value)
    except ValueError as exc:
        raise ValueError(f"Invalid integer config: [{section}] {option}={value!r}") from exc


def _split_values(raw_value):
    """将逗号或换行分隔的配置值拆成列表，并过滤空字符串。"""
    if not raw_value:
        return []
    values = raw_value.replace("\n", ",").split(",")
    return [value.strip() for value in values if value.strip()]


class DataProvider:
    """为 Locust 脚本提供运行数据，目前主要提供随机 Token。"""

    _tokens = None

    @classmethod
    def token_list(cls):
        """
        从配置中读取 Token 列表并随机返回一个 Token。

        Token 来源优先级：
        1. 环境变量 MYBD_LOCUST_TOKENS
        2. config.ini 的 [tokens] values
        3. 环境变量 MYBD_LOCUST_DEFAULT_TOKEN
        4. config.ini 的 [tokens] default_token
        """
        if cls._tokens is None:
            raw_tokens = get_config_value("tokens", "values", "", "MYBD_LOCUST_TOKENS")
            fallback_token = get_config_value("tokens", "default_token", "", "MYBD_LOCUST_DEFAULT_TOKEN")
            tokens = _split_values(raw_tokens)
            if fallback_token:
                tokens.append(fallback_token)
            cls._tokens = list(dict.fromkeys(tokens))

        if not cls._tokens:
            raise RuntimeError(
                "No Locust token configured. Set MYBD_LOCUST_TOKENS or "
                "configure [tokens] values in config.ini."
            )
        return random.choice(cls._tokens)

    def data1(self):
        """历史预留方法，当前无业务逻辑；保留以兼容旧调用。"""
        pass


class data(DataProvider):
    """兼容旧脚本中的 data 类名，实际能力继承自 DataProvider。"""

"""
通用工具模块
"""
import json
from datetime import datetime
from pathlib import Path
from typing import Any, Optional


def ensure_dir(path: Path) -> Path:
    """确保目录存在，不存在则创建"""
    path.mkdir(parents=True, exist_ok=True)
    return path


def load_json(file_path: Path) -> dict:
    """加载 JSON 文件"""
    with open(file_path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_json(data: Any, file_path: Path, indent: int = 2) -> None:
    """保存数据到 JSON 文件"""
    ensure_dir(file_path.parent)
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=indent)


def get_timestamp(fmt: str = "%Y-%m-%d %H:%M:%S") -> str:
    """获取当前时间戳字符串"""
    return datetime.now().strftime(fmt)


def get_date_str(fmt: str = "%Y-%m-%d") -> str:
    """获取当前日期字符串"""
    return datetime.now().strftime(fmt)


def truncate_text(text: str, max_length: int = 100, suffix: str = "...") -> str:
    """截断文本到指定长度"""
    if len(text) <= max_length:
        return text
    return text[:max_length - len(suffix)] + suffix


def safe_get(data: dict, *keys: str, default: Any = None) -> Any:
    """
    安全获取嵌套字典中的值
    
    Example:
        safe_get(data, "a", "b", "c") 等同于 data.get("a", {}).get("b", {}).get("c")
    """
    result = data
    for key in keys:
        if isinstance(result, dict):
            result = result.get(key, default)
        else:
            return default
    return result

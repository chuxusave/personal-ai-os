"""
用户上下文模块 - 负责读取和管理用户简历信息
"""
from pathlib import Path
from typing import List, Optional

import yaml
from pydantic import BaseModel, Field

from config.settings import settings


class BasicInfo(BaseModel):
    """基本信息"""
    role: str = Field(description="当前角色/职位")
    experience_years: int = Field(description="工作年限")
    location: str = Field(description="所在城市")
    summary: str = Field(description="个人简介")


class Skills(BaseModel):
    """技能列表"""
    frontend: List[str] = Field(default_factory=list, description="前端技能")
    ai: List[str] = Field(default_factory=list, description="AI相关技能")
    backend: List[str] = Field(default_factory=list, description="后端技能")


class Preferences(BaseModel):
    """求职偏好"""
    min_salary: int = Field(description="最低薪资要求")
    target_positions: List[str] = Field(default_factory=list, description="目标职位")
    preferred_cities: List[str] = Field(default_factory=list, description="期望城市")
    work_type: str = Field(default="full-time", description="工作类型")


class UserProfile(BaseModel):
    """用户完整简历模型"""
    basic_info: BasicInfo
    skills: Skills
    preferences: Preferences
    career_highlights: List[str] = Field(default_factory=list, description="职业亮点")
    
    def get_summary(self) -> str:
        """获取简历摘要"""
        return (
            f"【{self.basic_info.role}】\n"
            f"经验: {self.basic_info.experience_years}年 | 城市: {self.basic_info.location}\n"
            f"简介: {self.basic_info.summary}\n"
            f"AI技能: {', '.join(self.skills.ai)}\n"
            f"期望职位: {', '.join(self.preferences.target_positions)}"
        )


def load_profile(profile_path: Optional[Path] = None) -> UserProfile:
    """
    从 YAML 文件加载用户简历
    
    Args:
        profile_path: 配置文件路径，默认使用 settings 中的路径
        
    Returns:
        UserProfile: 用户简历对象
        
    Raises:
        FileNotFoundError: 配置文件不存在
        ValueError: 配置文件格式错误
    """
    path = profile_path or settings.profile_path
    
    if not path.exists():
        raise FileNotFoundError(f"Profile 配置文件不存在: {path}")
    
    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    
    if not data:
        raise ValueError(f"Profile 配置文件为空: {path}")
    
    return UserProfile(**data)


# 全局用户上下文（延迟加载）
_user_profile: Optional[UserProfile] = None


def get_user_profile() -> UserProfile:
    """获取用户简历单例"""
    global _user_profile
    if _user_profile is None:
        _user_profile = load_profile()
    return _user_profile

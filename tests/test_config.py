"""
配置加载测试
"""
import pytest
from pathlib import Path

from domain.user_context import load_profile, UserProfile
from config.settings import settings, CONFIG_DIR


class TestProfileLoading:
    """测试 Profile 配置加载"""
    
    def test_load_profile_success(self):
        """测试成功加载 profile.yaml"""
        profile = load_profile()
        
        assert profile is not None
        assert isinstance(profile, UserProfile)
    
    def test_profile_basic_info(self):
        """测试基本信息字段"""
        profile = load_profile()
        
        assert profile.basic_info.experience_years == 8
        assert profile.basic_info.location == "Hangzhou"
        assert profile.basic_info.role == "AI Engineer (Transitioning)"
    
    def test_profile_skills(self):
        """测试技能列表"""
        profile = load_profile()
        
        assert "React" in profile.skills.frontend
        assert "RAG" in profile.skills.ai
        assert "LangGraph" in profile.skills.ai
    
    def test_profile_preferences(self):
        """测试偏好设置"""
        profile = load_profile()
        
        assert profile.preferences.min_salary == 25000
        assert "AI Engineer" in profile.preferences.target_positions
    
    def test_profile_summary(self):
        """测试简历摘要生成"""
        profile = load_profile()
        summary = profile.get_summary()
        
        assert "AI Engineer" in summary
        assert "8年" in summary
    
    def test_load_profile_not_found(self):
        """测试加载不存在的配置文件"""
        fake_path = Path("/nonexistent/profile.yaml")
        
        with pytest.raises(FileNotFoundError):
            load_profile(fake_path)


class TestSettingsConfig:
    """测试 Settings 配置"""
    
    def test_settings_instance(self):
        """测试配置单例"""
        assert settings is not None
    
    def test_profile_path_exists(self):
        """测试 profile 路径配置"""
        assert settings.profile_path.exists()
    
    def test_default_environment(self):
        """测试默认环境"""
        assert settings.env == "development"

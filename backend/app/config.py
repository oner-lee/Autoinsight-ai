"""AutoInsight AI 后端配置。敏感配置只从环境变量/.env读取，绝不进入前端。"""
import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent  # backend/
PROJECT_DIR = BASE_DIR.parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

# 加载 backend/.env（不覆盖已有环境变量）
load_dotenv(BASE_DIR / ".env")


class Settings:
    database_url: str = os.getenv("DATABASE_URL", f"sqlite:///{(DATA_DIR / 'autoinsight.db').as_posix()}")
    # AI Provider（可选增强，全部留空则使用纯规则引擎）
    llm_api_base: str = os.getenv("LLM_API_BASE", "")
    llm_api_key: str = os.getenv("LLM_API_KEY", "")
    llm_model: str = os.getenv("LLM_MODEL", "")
    llm_temperature: float = float(os.getenv("LLM_TEMPERATURE", "0.3"))
    llm_timeout: int = int(os.getenv("LLM_TIMEOUT", "60"))
    llm_max_tokens: int = int(os.getenv("LLM_MAX_TOKENS", "2000"))
    # 可选：搜索服务（深度研究联网检索）
    search_api_key: str = os.getenv("SEARCH_API_KEY", "")
    search_api_base: str = os.getenv("SEARCH_API_BASE", "")  # Brave: https://api.search.brave.com/res/v1/web/search
    # 采集
    collect_timeout: int = int(os.getenv("COLLECT_TIMEOUT", "20"))
    fetch_fulltext: bool = os.getenv("FETCH_FULLTEXT", "1") == "1"
    fulltext_max_per_run: int = int(os.getenv("FULLTEXT_MAX_PER_RUN", "20"))
    scheduler_enabled: bool = os.getenv("SCHEDULER_ENABLED", "1") == "1"
    # 可选：启动后立即补采一次（云端首次部署/长时间停机后快速有数据）
    collect_on_startup: bool = os.getenv("COLLECT_ON_STARTUP", "0") == "1"
    port: int = int(os.getenv("PORT", "8300"))
    timezone: str = "Asia/Shanghai"
    # 前端构建产物（存在时由后端直接托管）
    frontend_dist: Path = PROJECT_DIR / "frontend" / "dist"


settings = Settings()


def llm_configured() -> bool:
    return bool(settings.llm_api_base and settings.llm_api_key and settings.llm_model)


def search_configured() -> bool:
    return bool(settings.search_api_key and settings.search_api_base)
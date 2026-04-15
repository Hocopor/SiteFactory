from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file='.env', env_file_encoding='utf-8', extra='ignore')

    app_env: str = 'development'
    app_host: str = '0.0.0.0'
    app_port: int = 8000
    app_version: str = 'v6'
    admin_api_token: str = ''
    admin_username: str = 'admin'
    admin_password: str = ''
    database_url: str = 'sqlite:///./data/sitefactory.db'
    redis_url: str = 'redis://localhost:6379/0'
    storage_root: str = './data/storage'
    backup_root: str = './data/backups'
    public_base_url: str = 'http://localhost:8000'
    orchestrator_poll_seconds: int = 3
    event_stream_poll_ms: int = 1200
    auto_fix_max_attempts: int = 4
    max_upload_mb: int = 100
    git_user_name: str = 'Site Factory Bot'
    git_user_email: str = 'bot@example.com'
    cors_allow_origins: str = '*'
    trusted_hosts: str = 'localhost,127.0.0.1'
    diagnostics_enable: bool = True
    queue_backlog_warn_threshold: int = 10
    failed_runs_warn_threshold: int = 3

    default_provider: str = 'stub'
    deepseek_api_key: str = ''
    deepseek_base_url: str = 'https://api.deepseek.com'
    deepseek_model: str = 'deepseek-chat'
    codex_cli_bin: str = 'codex'
    codex_command_template: str = ''
    codex_auth_mode: str = 'chatgpt'

    stt_model: str = 'small'
    stt_device: str = 'cpu'
    stt_compute_type: str = 'int8'
    stt_base_url: str = 'http://localhost:8090'

    vk_confirmation_token: str = ''
    vk_group_id: str = ''
    vk_access_token: str = ''
    vk_secret_token: str = ''

    github_owner: str = ''
    github_pat: str = ''
    github_app_id: str = ''
    github_installation_id: str = ''
    github_app_private_key: str = ''
    github_app_private_key_path: str = ''

    cloudflare_api_token: str = ''
    cloudflare_account_id: str = ''
    cloudflare_zone_id: str = ''
    cloudflare_tunnel_id: str = ''
    cloudflare_tunnel_cname: str = ''
    cloudflare_config_output: str = './infra/cloudflared/generated/config.yml'
    preview_domain_suffix: str = 'example.com'
    production_domain_suffix: str = 'example.com'
    api_public_hostname: str = 'api.example.com'

    @property
    def storage_path(self) -> Path:
        path = Path(self.storage_root)
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def backup_path(self) -> Path:
        path = Path(self.backup_root)
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def cloudflared_config_path(self) -> Path:
        return Path(self.cloudflare_config_output)

    @property
    def cors_allow_origins_list(self) -> list[str]:
        raw = [item.strip() for item in self.cors_allow_origins.split(',') if item.strip()]
        return raw or ['*']

    @property
    def trusted_hosts_list(self) -> list[str]:
        raw = [item.strip() for item in self.trusted_hosts.split(',') if item.strip()]
        return raw or ['localhost', '127.0.0.1']


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()

from pathlib import Path

import requests

from .config import get_settings
from .models import Project


class CloudflareService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.base_url = 'https://api.cloudflare.com/client/v4'

    def enabled(self) -> bool:
        return bool(self.settings.cloudflare_api_token and self.settings.cloudflare_zone_id and self.settings.cloudflare_tunnel_id)

    def _headers(self) -> dict[str, str]:
        return {
            'Authorization': f'Bearer {self.settings.cloudflare_api_token}',
            'Content-Type': 'application/json',
        }

    def _tunnel_target(self) -> str:
        return self.settings.cloudflare_tunnel_cname or f'{self.settings.cloudflare_tunnel_id}.cfargotunnel.com'

    def upsert_cname(self, hostname: str) -> dict:
        if not self.enabled() or not hostname:
            return {'enabled': False, 'hostname': hostname}
        zone = self.settings.cloudflare_zone_id
        target = self._tunnel_target()
        existing = requests.get(f'{self.base_url}/zones/{zone}/dns_records', headers=self._headers(), params={'type': 'CNAME', 'name': hostname}, timeout=30)
        existing.raise_for_status()
        result = existing.json().get('result', [])
        payload = {'type': 'CNAME', 'name': hostname, 'content': target, 'proxied': True}
        if result:
            record_id = result[0]['id']
            resp = requests.put(f'{self.base_url}/zones/{zone}/dns_records/{record_id}', headers=self._headers(), json=payload, timeout=30)
        else:
            resp = requests.post(f'{self.base_url}/zones/{zone}/dns_records', headers=self._headers(), json=payload, timeout=30)
        resp.raise_for_status()
        return resp.json()

    def generate_tunnel_config(self, projects: list[Project]) -> str:
        credentials = f'/etc/cloudflared/creds/{self.settings.cloudflare_tunnel_id}.json'
        lines = [
            f'tunnel: {self.settings.cloudflare_tunnel_id}',
            f'credentials-file: {credentials}',
            'ingress:',
            f'  - hostname: {self.settings.api_public_hostname}',
            '    service: http://api:8000',
        ]
        seen = {self.settings.api_public_hostname}
        for project in projects:
            for hostname in [project.preview_domain, project.primary_domain]:
                if hostname and hostname not in seen:
                    lines.append(f'  - hostname: {hostname}')
                    lines.append('    service: http://api:8000')
                    seen.add(hostname)
        lines.append('  - service: http_status:404')
        return '\n'.join(lines) + '\n'

    def write_generated_config(self, projects: list[Project]) -> Path:
        path = self.settings.cloudflared_config_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self.generate_tunnel_config(projects), encoding='utf-8')
        return path

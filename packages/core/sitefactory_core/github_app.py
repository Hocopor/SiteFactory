import time
from typing import Any

import jwt
import requests

from .config import get_settings


class GitHubService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.base_url = 'https://api.github.com'

    def enabled(self) -> bool:
        return bool(self.settings.github_owner and (self.settings.github_pat or (self.settings.github_app_id and (self.settings.github_app_private_key or self.settings.github_app_private_key_path))))

    def _private_key(self) -> str:
        if self.settings.github_app_private_key:
            return self.settings.github_app_private_key.replace('\\n', '\n')
        if self.settings.github_app_private_key_path:
            with open(self.settings.github_app_private_key_path, 'r', encoding='utf-8') as fh:
                return fh.read()
        return ''

    def app_jwt(self) -> str:
        now = int(time.time())
        payload = {'iat': now - 60, 'exp': now + 540, 'iss': self.settings.github_app_id}
        return jwt.encode(payload, self._private_key(), algorithm='RS256')

    def _headers(self, token: str) -> dict[str, str]:
        return {
            'Authorization': f'Bearer {token}',
            'Accept': 'application/vnd.github+json',
            'X-GitHub-Api-Version': '2022-11-28',
        }

    def installation_token(self) -> str:
        if self.settings.github_pat:
            return self.settings.github_pat
        if not self.settings.github_installation_id:
            raise RuntimeError('GITHUB_INSTALLATION_ID is required for GitHub App auth')
        resp = requests.post(
            f'{self.base_url}/app/installations/{self.settings.github_installation_id}/access_tokens',
            headers=self._headers(self.app_jwt()),
            timeout=30,
        )
        resp.raise_for_status()
        return resp.json()['token']

    def ensure_repo(self, slug: str, title: str) -> dict[str, Any]:
        if not self.enabled():
            return {'enabled': False, 'full_name': '', 'html_url': '', 'id': '', 'clone_url': '', 'default_branch': 'main'}
        token = self.installation_token()
        owner = self.settings.github_owner
        repo_name = slug
        get_resp = requests.get(f'{self.base_url}/repos/{owner}/{repo_name}', headers=self._headers(token), timeout=30)
        if get_resp.status_code == 200:
            data = get_resp.json()
            return {
                'enabled': True,
                'full_name': data['full_name'],
                'html_url': data.get('html_url', ''),
                'id': str(data.get('id', '')),
                'clone_url': data.get('clone_url', ''),
                'default_branch': data.get('default_branch', 'main'),
                'token': token,
            }
        create_resp = requests.post(
            f'{self.base_url}/orgs/{owner}/repos',
            headers=self._headers(token),
            json={'name': repo_name, 'description': title, 'private': True, 'auto_init': False},
            timeout=30,
        )
        if create_resp.status_code not in (200, 201, 422):
            return {'enabled': True, 'full_name': '', 'html_url': '', 'id': '', 'clone_url': '', 'default_branch': 'main', 'token': token, 'error': create_resp.text}
        if create_resp.status_code == 422:
            resp = requests.get(f'{self.base_url}/repos/{owner}/{repo_name}', headers=self._headers(token), timeout=30)
            resp.raise_for_status()
            data = resp.json()
        else:
            data = create_resp.json()
        return {
            'enabled': True,
            'full_name': data.get('full_name', ''),
            'html_url': data.get('html_url', ''),
            'id': str(data.get('id', '')),
            'clone_url': data.get('clone_url', ''),
            'default_branch': data.get('default_branch', 'main'),
            'token': token,
        }

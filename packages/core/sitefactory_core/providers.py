import json
import os
import subprocess
from typing import Protocol

import requests

from .config import get_settings
from .planner import SiteSchema, build_plan, build_schema, build_spec, schema_from_json


class Provider(Protocol):
    name: str
    def write_spec(self, title: str, prompt: str) -> str: ...
    def write_plan(self, prompt: str) -> str: ...
    def generate_schema(self, slug: str, title: str, prompt: str, media_context: dict | None = None, preferred_style: str = '') -> SiteSchema: ...


class StubProvider:
    name = 'stub'

    def write_spec(self, title: str, prompt: str) -> str:
        return build_spec(title, prompt)

    def write_plan(self, prompt: str) -> str:
        return build_plan(prompt)

    def generate_schema(self, slug: str, title: str, prompt: str, media_context: dict | None = None, preferred_style: str = '') -> SiteSchema:
        return build_schema(slug, title, prompt, media_context=media_context, preferred_style=preferred_style)


class DeepSeekProvider(StubProvider):
    name = 'deepseek'

    def __init__(self) -> None:
        self.settings = get_settings()

    def _chat(self, system: str, user: str) -> str:
        if not self.settings.deepseek_api_key:
            return ''
        url = self.settings.deepseek_base_url.rstrip('/') + '/chat/completions'
        resp = requests.post(
            url,
            headers={'Authorization': f'Bearer {self.settings.deepseek_api_key}', 'Content-Type': 'application/json'},
            json={
                'model': self.settings.deepseek_model,
                'temperature': 0.2,
                'messages': [
                    {'role': 'system', 'content': system},
                    {'role': 'user', 'content': user},
                ],
            },
            timeout=60,
        )
        resp.raise_for_status()
        data = resp.json()
        return data['choices'][0]['message']['content'].strip()

    def write_spec(self, title: str, prompt: str) -> str:
        text = self._chat('Ты продуктовый архитектор лендингов. Пиши краткое, структурированное ТЗ на русском.', f'Название проекта: {title}\n\nЗапрос:\n{prompt}')
        return text or super().write_spec(title, prompt)

    def write_plan(self, prompt: str) -> str:
        text = self._chat('Ты технический продюсер. Напиши живой пошаговый план реализации на русском.', prompt)
        return text or super().write_plan(prompt)

    def generate_schema(self, slug: str, title: str, prompt: str, media_context: dict | None = None, preferred_style: str = '') -> SiteSchema:
        media_json = json.dumps(media_context or {}, ensure_ascii=False)
        schema_prompt = (
            'Сгенерируй JSON для лендинга. Верни только JSON с ключами siteType, projectSlug, meta, style, hero, sections, contacts.\n'
            f'Название: {title}\nSlug: {slug}\nЗапрос: {prompt}\nПредпочитаемый стиль: {preferred_style or "auto"}\nMedia context: {media_json}'
        )
        text = self._chat('Ты архитектурный генератор schema-driven landing pages. Отвечай только JSON.', schema_prompt)
        if not text:
            return super().generate_schema(slug, title, prompt, media_context, preferred_style)
        cleaned = text.strip().removeprefix('```json').removesuffix('```').strip()
        try:
            return schema_from_json(cleaned)
        except Exception:
            return super().generate_schema(slug, title, prompt, media_context, preferred_style)


class CodexProvider(StubProvider):
    name = 'codex'

    def __init__(self) -> None:
        self.settings = get_settings()

    def _run_external(self, mode: str, payload: dict) -> str:
        template = self.settings.codex_command_template.strip()
        if not template:
            return ''
        env = os.environ.copy()
        env['SITE_FACTORY_MODE'] = mode
        env['SITE_FACTORY_PAYLOAD_JSON'] = json.dumps(payload, ensure_ascii=False)
        proc = subprocess.run(template, shell=True, capture_output=True, text=True, env=env, timeout=120)
        return proc.stdout.strip() if proc.returncode == 0 else ''

    def write_spec(self, title: str, prompt: str) -> str:
        text = self._run_external('spec', {'title': title, 'prompt': prompt})
        return text or super().write_spec(title, prompt)

    def write_plan(self, prompt: str) -> str:
        text = self._run_external('plan', {'prompt': prompt})
        return text or super().write_plan(prompt)

    def generate_schema(self, slug: str, title: str, prompt: str, media_context: dict | None = None, preferred_style: str = '') -> SiteSchema:
        text = self._run_external('schema', {'slug': slug, 'title': title, 'prompt': prompt, 'media_context': media_context or {}, 'preferred_style': preferred_style})
        if text:
            try:
                return schema_from_json(text)
            except Exception:
                pass
        return super().generate_schema(slug, title, prompt, media_context, preferred_style)


PROVIDERS = {
    'stub': StubProvider,
    'deepseek': DeepSeekProvider,
    'codex': CodexProvider,
}


def get_provider(name: str | None) -> Provider:
    settings = get_settings()
    chosen = (name or settings.default_provider or 'stub').lower()
    cls = PROVIDERS.get(chosen, StubProvider)
    try:
        return cls()
    except Exception:
        return StubProvider()

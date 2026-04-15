import json
import textwrap
from dataclasses import asdict, dataclass
from typing import Any


@dataclass
class SiteSchema:
    siteType: str
    projectSlug: str
    meta: dict
    style: dict
    hero: dict
    sections: list
    contacts: dict


STYLE_PRESETS = {
    'premium feminine': {
        'tone': 'premium feminine',
        'palette': ['#f6ece7', '#c89f8f', '#2b211f'],
        'surface': '#fff8f5',
        'fontDisplay': 'Cormorant Garamond, Georgia, serif',
        'fontBody': 'Inter, system-ui, sans-serif',
        'radius': 'soft',
        'accentLabel': 'Нежный премиум',
    },
    'luxury dark': {
        'tone': 'luxury dark',
        'palette': ['#151313', '#c6a57a', '#f4efe8'],
        'surface': '#1f1b1a',
        'fontDisplay': 'Cormorant Garamond, Georgia, serif',
        'fontBody': 'Inter, system-ui, sans-serif',
        'radius': 'elegant',
        'accentLabel': 'Тёмный luxury',
    },
    'minimal expert': {
        'tone': 'minimal expert',
        'palette': ['#f8fafc', '#0f172a', '#334155'],
        'surface': '#ffffff',
        'fontDisplay': 'Playfair Display, Georgia, serif',
        'fontBody': 'Inter, system-ui, sans-serif',
        'radius': 'clean',
        'accentLabel': 'Минимализм',
    },
    'service premium': {
        'tone': 'service premium',
        'palette': ['#f6f3ef', '#9c6b53', '#1f2937'],
        'surface': '#fffaf7',
        'fontDisplay': 'Cormorant Garamond, Georgia, serif',
        'fontBody': 'Inter, system-ui, sans-serif',
        'radius': 'soft',
        'accentLabel': 'Сервисный premium',
    },
}


def infer_style(prompt: str, preferred: str = '') -> dict:
    low = (prompt or '').lower()
    if preferred and preferred in STYLE_PRESETS:
        return STYLE_PRESETS[preferred]
    if any(word in low for word in ['неж', 'femin', 'beauty', 'женств', 'эстет']):
        return STYLE_PRESETS['premium feminine']
    if any(word in low for word in ['тём', 'дорог', 'lux', 'premium black', 'black']):
        return STYLE_PRESETS['luxury dark']
    if any(word in low for word in ['миним', 'эксперт', 'consult', 'clean']):
        return STYLE_PRESETS['minimal expert']
    return STYLE_PRESETS['service premium']


def _bullets(prompt: str) -> list[str]:
    low = (prompt or '').lower()
    if any(word in low for word in ['курс', 'обучен', 'урок']):
        return ['Показываем программу и результат', 'Снимаем страхи через FAQ и кейсы', 'Подталкиваем к записи на обучение']
    return ['Делаем сильный первый экран', 'Структурируем предложение по блокам', 'Доводим до preview и production без консоли']


def build_spec(title: str, prompt: str) -> str:
    bullets = '\n'.join(f'- {item}' for item in _bullets(prompt))
    return textwrap.dedent(
        f'''\
        # ТЗ

        ## Проект
        {title}

        ## Запрос пользователя
        {prompt}

        ## Цель
        Сделать сильный адаптивный лендинг с ощущением готовой коммерческой работы.

        ## Базовые требования
        {bullets}
        - Адаптивность на mobile / tablet / desktop
        - Блоки доверия, FAQ и CTA
        - Preview перед production
        - Простые будущие правки через чат
        '''
    ).strip()


def build_plan(prompt: str) -> str:
    return textwrap.dedent(
        f'''\
        # План реализации

        1. Разобрать запрос и последние медиа
        2. Выбрать style preset и структуру лендинга
        3. Привязать hero, gallery и video assets
        4. Обновить schema и отрендерить preview
        5. Прогнать QA и visual sanity checks
        6. Подготовить preview hostname
        7. После approve выкатить production и обновить manifest

        ## Запрос
        {prompt}
        '''
    ).strip()


def _base_sections(prompt: str) -> list[dict]:
    low = (prompt or '').lower()
    sections: list[dict] = [
        {
            'type': 'benefits',
            'title': 'Почему выбирают этот проект',
            'items': [
                {'title': 'Понятное предложение', 'text': 'Пользователь быстро понимает, что именно ему предлагают.'},
                {'title': 'Чистый визуал', 'text': 'Сайт выглядит аккуратно и собранно на всех экранах.'},
                {'title': 'Сильный CTA', 'text': 'В каждом ключевом блоке есть путь к заявке или записи.'},
            ],
        },
        {
            'type': 'services',
            'title': 'Что будет на лендинге',
            'items': [
                {'title': 'Первый экран', 'text': 'Главный оффер, фото и призыв к действию.'},
                {'title': 'Карточки', 'text': 'Понятные преимущества, услуги или форматы работы.'},
                {'title': 'Блок доверия', 'text': 'Отзывы, кейсы, FAQ и контакты.'},
            ],
        },
        {
            'type': 'testimonials',
            'title': 'Отзывы и доверие',
            'items': [
                {'quote': 'Сайт сразу объясняет ценность и вызывает доверие.', 'author': 'Клиент'},
                {'quote': 'Лендинг выглядит собранно и дорого даже на мобильном.', 'author': 'Пользователь'},
            ],
        },
        {
            'type': 'faq',
            'title': 'Частые вопросы',
            'items': [
                {'q': 'Можно ли потом поменять фото и тексты?', 'a': 'Да, просто сообщением в приложении или VK.'},
                {'q': 'Нужны ли навыки работы с хостингом?', 'a': 'Нет, система сама ведёт preview и production пайплайн.'},
            ],
        },
    ]
    if any(word in low for word in ['прайс', 'цена', 'стоим']):
        sections.insert(2, {
            'type': 'pricing',
            'title': 'Пакеты и стоимость',
            'items': [
                {'title': 'Базовый', 'price': 'от 15 000 ₽', 'text': 'Стартовый пакет для быстрого запуска.'},
                {'title': 'Оптимальный', 'price': 'от 25 000 ₽', 'text': 'Баланс скорости, качества и наполнения.'},
                {'title': 'Индивидуальный', 'price': 'по запросу', 'text': 'Под конкретную задачу и бренд.'},
            ],
        })
    if any(word in low for word in ['курс', 'программа', 'обучен']):
        sections.insert(2, {
            'type': 'program',
            'title': 'Программа и результат',
            'items': [
                {'title': 'Модуль 1', 'text': 'База и быстрый старт.'},
                {'title': 'Модуль 2', 'text': 'Практика и внедрение.'},
                {'title': 'Итог', 'text': 'Понятный результат и материалы для работы.'},
            ],
        })
    return sections


def _contacts_from_prompt(prompt: str) -> dict:
    low = (prompt or '').lower()
    city = 'Ваш город'
    if 'моск' in low:
        city = 'Москва'
    elif 'спб' in low or 'питер' in low:
        city = 'Санкт-Петербург'
    return {'phone': '+7 (900) 000-00-00', 'telegram': '@brand', 'address': city}


def _normalize_media(media_context: dict[str, Any] | None) -> dict[str, Any]:
    media_context = media_context or {}
    media_context.setdefault('hero', None)
    media_context.setdefault('gallery', [])
    media_context.setdefault('videos', [])
    return media_context


def build_schema(slug: str, title: str, prompt: str, media_context: dict[str, Any] | None = None, preferred_style: str = '') -> SiteSchema:
    media_context = _normalize_media(media_context)
    style = infer_style(prompt, preferred_style)
    low = (prompt or '').lower()
    subtitle = 'Красивый, понятный и адаптивный лендинг, который помогает быстро дойти до заявки.'
    if any(word in low for word in ['курс', 'обучен']):
        subtitle = 'Лендинг курса с ясной пользой, программой, кейсами и сильным оффером на запись.'
    elif any(word in low for word in ['салон', 'студ', 'услуг', 'beauty']):
        subtitle = 'Лендинг услуги с акцентом на визуал, доверие, эстетику и запись.'

    sections = _base_sections(prompt)

    gallery_assets = media_context.get('gallery', [])[:6]
    if gallery_assets:
        sections.insert(2, {
            'type': 'gallery',
            'title': 'Галерея проекта',
            'items': gallery_assets,
        })

    if media_context.get('videos'):
        sections.insert(3, {
            'type': 'video',
            'title': 'Видео и атмосфера проекта',
            'items': media_context.get('videos', [])[:1],
        })

    hero = {
        'eyebrow': style.get('accentLabel', 'Премиальный лендинг'),
        'title': title,
        'subtitle': subtitle,
        'ctaPrimary': 'Оставить заявку',
        'ctaSecondary': 'Посмотреть блоки',
        'media': media_context.get('hero') or {},
        'metrics': [
            {'label': 'Preview', 'value': 'готовится автоматически'},
            {'label': 'Правки', 'value': 'через чат и голос'},
            {'label': 'Deploy', 'value': 'после подтверждения'},
        ],
    }

    return SiteSchema(
        siteType='landing',
        projectSlug=slug,
        meta={'title': title, 'description': subtitle},
        style=style,
        hero=hero,
        sections=sections,
        contacts=_contacts_from_prompt(prompt),
    )


def schema_from_json(text: str) -> SiteSchema:
    data = json.loads(text)
    if 'meta' not in data:
        data['meta'] = {'title': data.get('hero', {}).get('title', ''), 'description': data.get('hero', {}).get('subtitle', '')}
    return SiteSchema(**data)


def dumps_schema(schema: SiteSchema) -> str:
    return json.dumps(asdict(schema), ensure_ascii=False, indent=2)

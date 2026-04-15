import html
import json
from pathlib import Path
from typing import Any

from .media import materialize_media_reference
from .planner import SiteSchema

CSS = """
:root {
  --bg: var(--bg-color);
  --accent: var(--accent-color);
  --text: var(--text-color);
  --surface: var(--surface-color);
  --radius-xl: 36px;
  --radius-lg: 24px;
  --radius-md: 18px;
  --shadow: 0 24px 80px rgba(17, 24, 39, 0.08);
}
* { box-sizing: border-box; }
html { scroll-behavior: smooth; }
body {
  margin: 0;
  font-family: var(--font-body);
  color: var(--text);
  background:
    radial-gradient(circle at top left, color-mix(in srgb, var(--accent) 12%, transparent), transparent 28%),
    linear-gradient(180deg, var(--bg), color-mix(in srgb, var(--bg) 88%, white));
  line-height: 1.6;
}
a { color: inherit; text-decoration: none; }
.container { width: min(1180px, calc(100% - 32px)); margin: 0 auto; }
.topbar { position: sticky; top: 0; z-index: 10; backdrop-filter: blur(14px); background: rgba(255,255,255,.66); border-bottom: 1px solid rgba(0,0,0,.06); }
.topbar-inner { display:flex; align-items:center; justify-content:space-between; gap:16px; padding: 14px 0; }
.brand { font-weight: 700; letter-spacing: .02em; }
.nav { display:flex; gap: 14px; flex-wrap:wrap; font-size: 14px; opacity: .85; }
.hero-wrap { padding: 20px 0 10px; }
.hero {
  display:grid;
  grid-template-columns: 1.04fr .96fr;
  gap: 28px;
  align-items: stretch;
  min-height: 72vh;
}
.panel {
  background: color-mix(in srgb, var(--surface) 84%, white);
  border: 1px solid rgba(0,0,0,.06);
  border-radius: var(--radius-xl);
  box-shadow: var(--shadow);
}
.hero-copy { padding: 40px; display:flex; flex-direction:column; justify-content:center; }
.eyebrow { display:inline-flex; align-self:flex-start; padding: 8px 12px; border-radius:999px; background: color-mix(in srgb, var(--accent) 12%, white); font-size: 12px; text-transform: uppercase; letter-spacing:.08em; }
.hero h1 { font-family: var(--font-display); font-size: clamp(42px, 6vw, 78px); line-height: .96; margin: 16px 0 14px; }
.hero p { font-size: 18px; max-width: 58ch; margin: 0; opacity: .9; }
.cta-row { display:flex; gap: 12px; flex-wrap:wrap; margin-top: 24px; }
.btn { display:inline-flex; align-items:center; justify-content:center; padding: 15px 22px; border-radius:999px; font-weight: 700; }
.btn-primary { background: var(--accent); color: white; }
.btn-secondary { background: rgba(255,255,255,.68); border: 1px solid rgba(0,0,0,.08); }
.hero-stats { display:grid; grid-template-columns:repeat(3, minmax(0, 1fr)); gap: 12px; margin-top: 28px; }
.hero-stat { background: rgba(255,255,255,.58); border-radius: 18px; padding: 14px 16px; border: 1px solid rgba(0,0,0,.06); }
.hero-stat strong { display:block; font-size: 14px; text-transform: uppercase; letter-spacing: .08em; opacity: .7; margin-bottom: 8px; }
.hero-media { overflow:hidden; min-height: 520px; position: relative; }
.hero-media img, .hero-media video { width:100%; height:100%; object-fit:cover; display:block; }
.hero-media::after { content:''; position:absolute; inset:auto 0 0 0; height:35%; background: linear-gradient(180deg, transparent, rgba(0,0,0,.12)); pointer-events:none; }
.section { padding: 18px 0 12px; }
.section-head { display:flex; justify-content:space-between; gap:18px; align-items:end; margin-bottom: 18px; }
.section-head h2 { font-family: var(--font-display); font-size: clamp(28px, 3vw, 46px); margin: 0; }
.section-head p { max-width: 48ch; opacity: .78; margin:0; }
.grid-3, .grid-2, .gallery-grid { display:grid; gap: 16px; }
.grid-3 { grid-template-columns:repeat(3, minmax(0,1fr)); }
.grid-2 { grid-template-columns:repeat(2, minmax(0,1fr)); }
.gallery-grid { grid-template-columns:repeat(3, minmax(0,1fr)); }
.tile, .quote, .faq-item, .price-card { background: color-mix(in srgb, var(--surface) 84%, white); border-radius: var(--radius-lg); border: 1px solid rgba(0,0,0,.06); padding: 22px; box-shadow: 0 8px 26px rgba(17,24,39,.05); }
.tile h3, .price-card h3 { margin: 0 0 8px; }
.gallery-item { overflow:hidden; border-radius: 28px; min-height: 280px; position:relative; }
.gallery-item img { width:100%; height:100%; object-fit:cover; display:block; }
.gallery-item .caption { position:absolute; left:14px; right:14px; bottom:14px; padding:12px 14px; border-radius: 14px; background: rgba(255,255,255,.78); backdrop-filter: blur(8px); font-size:14px; }
.video-card video { width:100%; border-radius: 28px; display:block; }
.faq-item strong { display:block; margin-bottom:8px; }
.contact-card { display:grid; grid-template-columns:repeat(3, minmax(0,1fr)); gap:16px; }
.contact-line { padding: 22px; background: color-mix(in srgb, var(--surface) 88%, white); border-radius: 22px; }
.badge { display:inline-flex; padding:7px 11px; border-radius:999px; background: color-mix(in srgb, var(--accent) 14%, white); font-size:12px; text-transform:uppercase; letter-spacing:.08em; }
.footer { padding: 24px 0 48px; font-size:14px; opacity:.72; }
@media (max-width: 980px) {
  .hero { grid-template-columns: 1fr; min-height: auto; }
  .hero-media { min-height: 360px; }
  .grid-3, .gallery-grid, .contact-card { grid-template-columns:1fr; }
  .grid-2 { grid-template-columns:1fr; }
  .hero-copy { padding: 28px; }
  .hero-stats { grid-template-columns:1fr; }
}
"""


def _escape(value: Any) -> str:
    return html.escape(str(value or ''))


def _render_media(media: dict[str, Any], out_dir: Path, css_class: str = '') -> str:
    src = materialize_media_reference(media or {}, out_dir)
    if not src:
        src = 'https://images.unsplash.com/photo-1524504388940-b1c1722653e1?auto=format&fit=crop&w=1400&q=80'
    alt = _escape(media.get('description') or media.get('slot_name') or 'media')
    if (media.get('type') or '').startswith('video') or media.get('kind') == 'video' or (src and src.lower().endswith(('.mp4', '.webm', '.mov'))):
        return f'<video class="{css_class}" src="{_escape(src)}" autoplay muted loop playsinline controls></video>'
    return f'<img class="{css_class}" src="{_escape(src)}" alt="{alt}" />'


def _section_head(title: str, subtitle: str = '') -> str:
    return f'<div class="section-head"><h2>{_escape(title)}</h2><p>{_escape(subtitle)}</p></div>'


def _benefit_cards(items: list[dict[str, Any]]) -> str:
    cards = []
    for item in items:
        cards.append(f'<article class="tile"><h3>{_escape(item.get("title", "Преимущество"))}</h3><p>{_escape(item.get("text", ""))}</p></article>')
    return f'<div class="grid-3">{"".join(cards)}</div>'


def _quote_cards(items: list[dict[str, Any]]) -> str:
    cards = []
    for item in items:
        cards.append(f'<article class="quote"><p>“{_escape(item.get("quote", item))}”</p><strong>{_escape(item.get("author", "Клиент"))}</strong></article>')
    return f'<div class="grid-2">{"".join(cards)}</div>'


def _faq(items: list[dict[str, Any]]) -> str:
    cards = []
    for item in items:
        cards.append(f'<article class="faq-item"><strong>{_escape(item.get("q", "Вопрос"))}</strong><div>{_escape(item.get("a", "Ответ"))}</div></article>')
    return ''.join(cards)


def _pricing(items: list[dict[str, Any]]) -> str:
    cards = []
    for item in items:
        cards.append(f'<article class="price-card"><span class="badge">Пакет</span><h3>{_escape(item.get("title", "Пакет"))}</h3><div style="font-size:28px;font-weight:700;margin:8px 0 10px;">{_escape(item.get("price", "по запросу"))}</div><p>{_escape(item.get("text", ""))}</p></article>')
    return f'<div class="grid-3">{"".join(cards)}</div>'


def _gallery(items: list[dict[str, Any]], out_dir: Path) -> str:
    cards = []
    for item in items:
        cards.append(f'<figure class="gallery-item">{_render_media(item, out_dir)}<figcaption class="caption">{_escape(item.get("description") or item.get("slot_name") or "Изображение проекта")}</figcaption></figure>')
    return f'<div class="gallery-grid">{"".join(cards)}</div>'


def _video(items: list[dict[str, Any]], out_dir: Path) -> str:
    item = items[0] if items else {}
    return f'<div class="video-card panel" style="padding:18px;">{_render_media(item, out_dir)}</div>'


def _render_section(section: dict[str, Any], out_dir: Path) -> str:
    stype = section.get('type', 'benefits')
    title = section.get('title', 'Секция')
    intro = section.get('intro', '')
    items = section.get('items', [])
    if stype in {'benefits', 'services', 'program'}:
        body = _benefit_cards(items)
    elif stype == 'testimonials':
        body = _quote_cards(items)
    elif stype == 'faq':
        body = _faq(items)
    elif stype == 'pricing':
        body = _pricing(items)
    elif stype == 'gallery':
        body = _gallery(items, out_dir)
    elif stype == 'video':
        body = _video(items, out_dir)
    else:
        body = _benefit_cards(items if isinstance(items, list) else [{'title': 'Секция', 'text': str(items)}])
    return f'<section class="section" id="{_escape(stype)}"><div class="container">{_section_head(title, intro)}{body}</div></section>'


def render_site(schema: SiteSchema, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    palette = schema.style.get('palette', ['#f8fafc', '#2563eb', '#0f172a'])
    display_font = schema.style.get('fontDisplay', 'Cormorant Garamond, Georgia, serif')
    body_font = schema.style.get('fontBody', 'Inter, system-ui, sans-serif')
    surface = schema.style.get('surface', '#ffffff')
    nav_links = ''.join(f'<a href="#{_escape(section.get("type", "section"))}">{_escape(section.get("title", section.get("type", "Секция")))}</a>' for section in schema.sections[:5])
    section_html = ''.join(_render_section(section, out_dir) for section in schema.sections)
    hero_media = _render_media(schema.hero.get('media') or {}, out_dir)
    metrics_html = ''.join(f'<div class="hero-stat"><strong>{_escape(item.get("label", "Факт"))}</strong><span>{_escape(item.get("value", ""))}</span></div>' for item in schema.hero.get('metrics', []))
    doc = f'''<!doctype html>
<html lang="ru">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{_escape(schema.meta.get('title') or schema.hero.get('title') or 'Landing')}</title>
  <meta name="description" content="{_escape(schema.meta.get('description') or schema.hero.get('subtitle') or 'Landing page')}" />
  <style>:root {{ --bg-color:{palette[0]}; --accent-color:{palette[1]}; --text-color:{palette[2]}; --surface-color:{surface}; --font-display:{display_font}; --font-body:{body_font}; }} {CSS}</style>
</head>
<body>
  <header class="topbar">
    <div class="container topbar-inner">
      <div class="brand">{_escape(schema.meta.get('title') or schema.hero.get('title') or 'Brand')}</div>
      <nav class="nav">{nav_links}<a href="#contacts">Контакты</a></nav>
    </div>
  </header>
  <main>
    <div class="hero-wrap">
      <section class="container hero">
        <div class="panel hero-copy">
          <span class="eyebrow">{_escape(schema.hero.get('eyebrow') or schema.style.get('tone') or 'premium landing')}</span>
          <h1>{_escape(schema.hero.get('title') or 'Премиальный лендинг')}</h1>
          <p>{_escape(schema.hero.get('subtitle') or 'Красивый и понятный лендинг.')}</p>
          <div class="cta-row">
            <a class="btn btn-primary" href="#contacts">{_escape(schema.hero.get('ctaPrimary') or 'Оставить заявку')}</a>
            <a class="btn btn-secondary" href="#benefits">{_escape(schema.hero.get('ctaSecondary') or 'Посмотреть подробнее')}</a>
          </div>
          <div class="hero-stats">{metrics_html}</div>
        </div>
        <div class="panel hero-media">{hero_media}</div>
      </section>
    </div>
    {section_html}
    <section id="contacts" class="section">
      <div class="container">{_section_head('Контакты', 'Здесь пользователь может быстро перейти к заявке, записи или диалогу.')}
        <div class="contact-card">
          <div class="contact-line"><span class="badge">Телефон</span><h3>{_escape(schema.contacts.get('phone', ''))}</h3></div>
          <div class="contact-line"><span class="badge">Telegram</span><h3>{_escape(schema.contacts.get('telegram', ''))}</h3></div>
          <div class="contact-line"><span class="badge">Адрес</span><h3>{_escape(schema.contacts.get('address', ''))}</h3></div>
        </div>
      </div>
    </section>
    <footer class="footer"><div class="container">Сделано через Site Factory v5 · schema-driven landing engine</div></footer>
  </main>
  <script id="site-schema" type="application/json">{html.escape(json.dumps(schema.__dict__, ensure_ascii=False))}</script>
</body>
</html>'''
    (out_dir / 'index.html').write_text(doc, encoding='utf-8')

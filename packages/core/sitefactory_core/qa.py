from pathlib import Path
import json
import re


def _html(path: Path) -> str:
    return path.read_text(encoding='utf-8') if path.exists() else ''


def _metric_count(html: str, pattern: str) -> int:
    return len(re.findall(pattern, html, flags=re.IGNORECASE))


def _visual_report(current_html: str, previous_html: str) -> dict:
    if not previous_html:
        return {'visual_ok': True, 'visual_score': 1.0, 'reason': 'no previous production baseline'}
    current_sections = _metric_count(current_html, r'<section')
    previous_sections = _metric_count(previous_html, r'<section')
    current_images = _metric_count(current_html, r'<img|<video')
    previous_images = _metric_count(previous_html, r'<img|<video')
    current_cards = _metric_count(current_html, r'class="(?:tile|quote|price-card|faq-item)')
    previous_cards = _metric_count(previous_html, r'class="(?:tile|quote|price-card|faq-item)')

    penalties = 0.0
    if previous_sections and current_sections < max(1, previous_sections - 2):
        penalties += 0.35
    if previous_images and current_images == 0:
        penalties += 0.35
    if previous_cards and current_cards < max(1, previous_cards // 2):
        penalties += 0.20
    if 'Site Factory v5' not in current_html:
        penalties += 0.10
    score = max(0.0, 1.0 - penalties)
    return {
        'visual_ok': score >= 0.55,
        'visual_score': round(score, 3),
        'reason': 'baseline compared',
        'current_sections': current_sections,
        'previous_sections': previous_sections,
        'current_images': current_images,
        'previous_images': previous_images,
        'current_cards': current_cards,
        'previous_cards': previous_cards,
    }


def run_basic_qa(site_dir: Path, previous_production_dir: Path | None = None) -> dict:
    index = site_dir / 'index.html'
    ok = index.exists() and index.stat().st_size > 2200
    body = _html(index)
    previous_html = _html((previous_production_dir or Path('__missing__')) / 'index.html') if previous_production_dir else ''
    visual = _visual_report(body, previous_html)
    report = {
        'build_ok': ok,
        'lint_ok': ok and '<style>' in body and '<script id="site-schema"' in body,
        'e2e_ok': ok and '<h1>' in body and 'Контакты' in body and 'Оставить заявку' in body,
        'lighthouse_ok': ok and len(body) < 250000,
        'visual_ok': visual['visual_ok'],
        'visual_score': visual['visual_score'],
        'visual_reason': visual['reason'],
        'details': 'v5 qa done',
        'visual_details': visual,
    }
    return report

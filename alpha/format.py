"""Company dossier folder format, stdlib Markdown/frontmatter parser, and privacy validator."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from PIL import Image, UnidentifiedImageError

VALID_RATINGS = frozenset({'BUY', 'HOLD', 'SELL', ''})
VALID_IMPACTS = frozenset({'major', 'minor', 'no_change'})
VALID_UPDATE_TYPES = frozenset({'Initiation', 'Earnings', 'Model Update', 'News', 'Valuation', 'Note'})
_UPDATE_TYPE_ALIASES = {
    'initiation': 'Initiation',
    'earnings': 'Earnings',
    'model_update': 'Model Update',
    'model update': 'Model Update',
    'news': 'News',
    'valuation': 'Valuation',
    'note': 'Note',
}
VALID_IMAGE_EXTS = frozenset({'.png', '.jpg', '.jpeg'})

_DATE_RE = re.compile(r'^\d{4}-\d{2}-\d{2}$')
_TICKER_RE = re.compile(r'^[a-z0-9][a-z0-9-]{0,19}$')
_HEADING_RE = re.compile(r'^(#{1,4})\s+(.*)$')
_IMAGE_LINE_RE = re.compile(r'^!\[([^\]]*)\]\(([^)]+)\)\s*$')
_OL_RE = re.compile(r'^(\d+)\.\s+(.*)$')
_UL_RE = re.compile(r'^[-*]\s+(.*)$')
_SUB_ITEM_RE = re.compile(r'^\s{2,}(?:[-*]|\d+\.)\s+(.*)$')
_SEP_CELL_RE = re.compile(r'^:?-{3,}:?$')
_NUMERIC_PREFIX_RE = re.compile(r'^\d+[-_ ]+')

_PRIVACY_PATTERNS = (
    ('local macOS path', re.compile(r'/Users/')),
    ('local Linux path', re.compile(r'/home/')),
    ('local Windows path', re.compile(r'[A-Za-z]:\\Users\\')),
    ('private vault reference', re.compile(r'\b\w+_vault\b|02-areas/|04-archive/|legacy_vault', re.IGNORECASE)),
    ('local file URI', re.compile(r'file://', re.IGNORECASE)),
    ('personal email', re.compile(r'[\w.+-]+@(?:gmail|yahoo|icloud|outlook|hotmail|protonmail|proton)\.com\b', re.IGNORECASE)),
)


def slugify(text: str) -> str:
    """Convert heading or filename text into a stable lowercase URL slug."""
    cleaned = text.lower().strip()
    cleaned = re.sub(r'[^a-z0-9]+', '-', cleaned)
    return cleaned.strip('-') or 'section'


def _strip_quotes(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in ('"', "'"):
        inner = value[1:-1]
        if value[0] == '"':
            inner = inner.replace('\\"', '"').replace('\\\\', '\\')
        else:
            inner = inner.replace("\\'", "'")
        return inner
    return value


def parse_frontmatter(text: str) -> tuple[dict[str, Any], str]:
    """Parse minimal YAML frontmatter (scalars and lists) without external YAML deps."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != '---':
        return {}, text
    end_idx = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == '---':
            end_idx = idx
            break
    if end_idx is None:
        return {}, text

    meta: dict[str, Any] = {}
    current_list_key: str | None = None
    for raw in lines[1:end_idx]:
        stripped = raw.strip()
        if not stripped or stripped.startswith('#'):
            continue
        if stripped.startswith('- ') and current_list_key is not None:
            meta[current_list_key].append(_strip_quotes(stripped[2:]))
            continue
        current_list_key = None
        if ':' not in raw:
            continue
        key, _, rest = raw.partition(':')
        key = key.strip()
        val = rest.strip()
        if not val:
            meta[key] = []
            current_list_key = key
        elif val.startswith('[') and val.endswith(']'):
            inner = val[1:-1].strip()
            meta[key] = [_strip_quotes(item) for item in inner.split(',') if item.strip()] if inner else []
        else:
            meta[key] = _strip_quotes(val)

    body = '\n'.join(lines[end_idx + 1:])
    if text.endswith('\n'):
        body += '\n'
    return meta, body


def _split_table_row(line: str) -> list[str]:
    stripped = line.strip()
    stripped = stripped.removeprefix('|')
    stripped = stripped.removesuffix('|')
    return [cell.strip() for cell in stripped.split('|')]


def _is_table_separator(line: str) -> bool:
    cells = _split_table_row(line)
    return bool(cells) and all(_SEP_CELL_RE.match(cell) for cell in cells)


def _table_alignments(sep_line: str) -> list[str]:
    aligns: list[str] = []
    for cell in _split_table_row(sep_line):
        if cell.startswith(':') and cell.endswith(':'):
            aligns.append('center')
        elif cell.endswith(':'):
            aligns.append('right')
        else:
            aligns.append('left')
    return aligns


def parse_markdown(text: str) -> list[dict[str, Any]]:
    """Parse Equity Research Markdown into structured blocks."""
    lines = text.splitlines()
    blocks: list[dict[str, Any]] = []
    para: list[str] = []
    i = 0

    def flush_para() -> None:
        if para:
            blocks.append({'type': 'p', 'text': ' '.join(para).strip()})
            para.clear()

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        if not stripped:
            flush_para()
            i += 1
            continue

        if stripped in ('---', '***', '___'):
            flush_para()
            blocks.append({'type': 'hr'})
            i += 1
            continue

        heading_match = _HEADING_RE.match(stripped)
        if heading_match:
            flush_para()
            level = max(2, min(4, len(heading_match.group(1))))
            blocks.append({'type': 'h', 'level': level, 'text': heading_match.group(2).strip()})
            i += 1
            continue

        image_match = _IMAGE_LINE_RE.match(stripped)
        if image_match:
            flush_para()
            blocks.append({
                'type': 'image',
                'src': image_match.group(2).strip(),
                'caption': image_match.group(1).strip(),
            })
            i += 1
            continue

        if stripped.startswith('|') and i + 1 < len(lines) and _is_table_separator(lines[i + 1]):
            flush_para()
            header = _split_table_row(line)
            align = _table_alignments(lines[i + 1])
            i += 2
            rows: list[list[str]] = []
            while i < len(lines) and lines[i].strip().startswith('|'):
                row = _split_table_row(lines[i])
                if len(row) < len(header):
                    row.extend([''] * (len(header) - len(row)))
                elif len(row) > len(header):
                    row = row[:len(header)]
                rows.append(row)
                i += 1
            blocks.append({
                'type': 'table',
                'header': header,
                'align': align,
                'rows': rows,
            })
            continue

        if stripped.startswith('>'):
            flush_para()
            quote_lines: list[str] = []
            while i < len(lines) and lines[i].strip().startswith('>'):
                q = lines[i].strip()[1:].strip()
                if q:
                    quote_lines.append(q)
                i += 1
            blocks.append({'type': 'quote', 'text': ' '.join(quote_lines)})
            continue

        ol_match = _OL_RE.match(stripped)
        ul_match = _UL_RE.match(stripped)
        if ol_match or ul_match:
            flush_para()
            kind = 'ol' if ol_match else 'ul'
            raw_items: list[tuple[str, list[str]]] = []
            while i < len(lines):
                cur = lines[i]
                cur_stripped = cur.strip()
                if not cur_stripped:
                    break
                sub_match = _SUB_ITEM_RE.match(cur)
                if sub_match and raw_items:
                    raw_items[-1][1].append(sub_match.group(1).strip())
                    i += 1
                    continue
                item_match = _OL_RE.match(cur_stripped) if kind == 'ol' else _UL_RE.match(cur_stripped)
                if not item_match:
                    break
                text_val = item_match.group(2 if kind == 'ol' else 1).strip()
                raw_items.append((text_val, []))
                i += 1
            items: list[Any] = [
                {'text': main_text, 'sub': subs} if subs else main_text
                for main_text, subs in raw_items
            ]
            blocks.append({'type': kind, 'items': items})
            continue

        if para and stripped.startswith('**'):
            flush_para()
        para.append(stripped)
        i += 1

    flush_para()
    return blocks


def _item_text(item: Any) -> str:
    if isinstance(item, dict):
        parts = [str(item.get('text', ''))]
        parts.extend(str(sub) for sub in item.get('sub') or [])
        return ' '.join(parts)
    return str(item)


def block_text(block: dict[str, Any]) -> str:
    """Extract plain text from a block for word counts and indexing."""
    btype = block.get('type')
    if btype in ('p', 'h', 'quote'):
        return str(block.get('text') or '')
    if btype in ('ul', 'ol'):
        return '\n'.join(_item_text(item) for item in block.get('items') or [])
    if btype == 'table':
        parts = list(block.get('header') or [])
        for row in block.get('rows') or []:
            parts.extend(row)
        return ' '.join(str(cell) for cell in parts if cell)
    if btype == 'image':
        return str(block.get('caption') or '')
    return ''


def word_count(text: str) -> int:
    return len(re.findall(r'\S+', text or ''))


def _derive_group_title(dir_name: str) -> str:
    clean = _NUMERIC_PREFIX_RE.sub('', dir_name)
    return ' '.join(word.capitalize() for word in clean.replace('_', '-').split('-') if word) or dir_name


def _derive_section_slug(filename: str) -> str:
    stem = Path(filename).stem
    clean = _NUMERIC_PREFIX_RE.sub('', stem)
    return slugify(clean or stem)


def _derive_update_slug(filename: str) -> str:
    return slugify(Path(filename).stem)


def load_company(folder: Path) -> dict[str, Any]:
    """Read an Alpha company folder from disk without failing on partial inputs."""
    folder = Path(folder)
    meta_path = folder / 'company.json'
    meta: dict[str, Any] = {}
    if meta_path.is_file():
        try:
            meta = json.loads(meta_path.read_text(encoding='utf-8'))
        except json.JSONDecodeError as exc:
            meta = {'_json_error': str(exc)}

    synthesis_raw = ''
    synthesis_blocks: list[dict[str, Any]] = []
    synthesis_path = folder / 'synthesis.md'
    if synthesis_path.is_file():
        synthesis_raw = synthesis_path.read_text(encoding='utf-8')
        _, body = parse_frontmatter(synthesis_raw)
        synthesis_blocks = parse_markdown(body)

    sections: list[dict[str, Any]] = []
    dossier_dir = folder / 'dossier'
    if dossier_dir.is_dir():
        group_dirs = sorted(p for p in dossier_dir.iterdir() if p.is_dir())
        if group_dirs:
            for g_dir in group_dirs:
                group_meta_path = g_dir / 'group.json'
                if group_meta_path.is_file():
                    g_meta = json.loads(group_meta_path.read_text(encoding='utf-8'))
                    group_title = str(g_meta.get('title') or _derive_group_title(g_dir.name))
                else:
                    group_title = _derive_group_title(g_dir.name)
                group_slug = slugify(g_dir.name)
                for md_path in sorted(g_dir.glob('*.md')):
                    raw = md_path.read_text(encoding='utf-8')
                    fm, body = parse_frontmatter(raw)
                    title = str(fm.get('title') or _derive_group_title(md_path.stem))
                    sec_slug = str(fm.get('slug') or _derive_section_slug(md_path.name))
                    sections.append({
                        'ordinal': len(sections),
                        'group_slug': group_slug,
                        'group_title': group_title,
                        'slug': sec_slug,
                        'title': title,
                        'updated_at': str(fm.get('updated_at') or meta.get('updated_at') or ''),
                        'revision_note': str(fm.get('revision_note') or ''),
                        'blocks': parse_markdown(body),
                        'raw_text': raw,
                        'source_file': str(md_path.relative_to(folder)),
                    })
        else:
            for md_path in sorted(dossier_dir.glob('*.md')):
                raw = md_path.read_text(encoding='utf-8')
                fm, body = parse_frontmatter(raw)
                title = str(fm.get('title') or _derive_group_title(md_path.stem))
                sec_slug = str(fm.get('slug') or _derive_section_slug(md_path.name))
                sections.append({
                    'ordinal': len(sections),
                    'group_slug': 'dossier',
                    'group_title': 'Dossier',
                    'slug': sec_slug,
                    'title': title,
                    'updated_at': str(fm.get('updated_at') or meta.get('updated_at') or ''),
                    'revision_note': str(fm.get('revision_note') or ''),
                    'blocks': parse_markdown(body),
                    'raw_text': raw,
                    'source_file': str(md_path.relative_to(folder)),
                })

    updates: list[dict[str, Any]] = []
    updates_dir = folder / 'updates'
    if updates_dir.is_dir():
        for md_path in sorted(updates_dir.glob('*.md'), reverse=True):
            raw = md_path.read_text(encoding='utf-8')
            fm, body = parse_frontmatter(raw)
            revised = fm.get('revised_sections') or []
            if isinstance(revised, str):
                revised = [item.strip() for item in revised.split(',') if item.strip()]
            raw_type = str(fm.get('type') or 'Note').strip()
            norm_type = _UPDATE_TYPE_ALIASES.get(raw_type.lower(), raw_type)
            updates.append({
                'slug': str(fm.get('slug') or _derive_update_slug(md_path.name)),
                'published_date': str(fm.get('date') or ''),
                'title': str(fm.get('title') or md_path.stem),
                'update_type': norm_type,
                'impact': str(fm.get('impact') or 'minor').lower(),
                'summary': str(fm.get('summary') or ''),
                'rating_after': str(fm.get('rating_after') or ''),
                'price_target_after': str(fm.get('price_target_after') or ''),
                'revised_sections': list(revised),
                'blocks': parse_markdown(body),
                'raw_text': raw,
                'source_file': str(md_path.relative_to(folder)),
            })
        updates.sort(key=lambda u: (u['published_date'], u['slug']), reverse=True)

    return {
        'meta': meta,
        'synthesis_raw': synthesis_raw,
        'synthesis_blocks': synthesis_blocks,
        'sections': sections,
        'updates': updates,
    }


def _scan_strings(obj: Any, prefix: str = '') -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []
    if isinstance(obj, str):
        found.append((prefix, obj))
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            found.extend(_scan_strings(item, f'{prefix}[{idx}]'))
    elif isinstance(obj, dict):
        for key, val in obj.items():
            sub = f'{prefix}.{key}' if prefix else str(key)
            found.extend(_scan_strings(val, sub))
    return found


def _check_privacy(text: str, location: str, errors: list[str]) -> None:
    for label, pattern in _PRIVACY_PATTERNS:
        match = pattern.search(text)
        if match:
            errors.append(
                f'Private/personal data detected ({label}) in {location}: {match.group(0)!r}'
            )


def _check_chart_asset(folder: Path, src: str, location: str, errors: list[str]) -> None:
    if not src.startswith('charts/'):
        errors.append(f'{location}: image path must start with "charts/": {src!r}')
        return
    rel = Path(src)
    if '..' in rel.parts or rel.suffix.lower() not in VALID_IMAGE_EXTS:
        errors.append(f'{location}: invalid chart filename or extension: {src!r}')
        return
    target = folder / rel
    if target.is_symlink():
        errors.append(f'{location}: chart must not be a symlink: {src!r}')
        return
    if not target.is_file():
        errors.append(f'{location}: missing chart asset {src!r}')
        return
    try:
        with Image.open(target) as img:
            img.verify()
    except (OSError, UnidentifiedImageError) as exc:
        errors.append(f'{location}: unreadable chart image {src!r}: {exc}')


def validate_company(company: dict[str, Any], folder: Path) -> list[str]:
    """Validate metadata schema, referenced charts, uniqueness, and public privacy rules."""
    folder = Path(folder)
    errors: list[str] = []
    meta = company.get('meta') or {}

    if not meta:
        errors.append('missing or empty company.json')
        return errors
    if '_json_error' in meta:
        errors.append(f'invalid JSON in company.json: {meta["_json_error"]}')
        return errors

    for field in ('ticker', 'name', 'thesis_one_liner', 'initiated_at', 'updated_at'):
        if not str(meta.get(field) or '').strip():
            errors.append(f'company.json: missing required field {field!r}')

    ticker = str(meta.get('ticker') or '')
    if ticker and not _TICKER_RE.match(ticker):
        errors.append(f'company.json: invalid ticker slug {ticker!r} (use lowercase a-z, 0-9, hyphens)')

    for date_field in ('initiated_at', 'updated_at', 'reference_date'):
        val = str(meta.get(date_field) or '').strip()
        if val and not _DATE_RE.match(val):
            errors.append(f'company.json: {date_field} must be YYYY-MM-DD, got {val!r}')

    rating = str(meta.get('rating') or '').upper()
    if rating not in VALID_RATINGS:
        errors.append(f'company.json: invalid rating {rating!r}')

    for loc, text in _scan_strings(meta, 'company.json'):
        _check_privacy(text, loc, errors)

    if company.get('synthesis_raw'):
        _check_privacy(company['synthesis_raw'], 'synthesis.md', errors)
    for block in company.get('synthesis_blocks') or []:
        if block.get('type') == 'image':
            _check_chart_asset(folder, block.get('src', ''), 'synthesis.md', errors)

    seen_sections: set[str] = set()
    for sec in company.get('sections') or []:
        loc = sec.get('source_file') or sec.get('slug')
        if sec['slug'] in seen_sections:
            errors.append(f'duplicate dossier section slug: {sec["slug"]!r}')
        seen_sections.add(sec['slug'])
        if sec['updated_at'] and not _DATE_RE.match(sec['updated_at']):
            errors.append(f'{loc}: invalid updated_at {sec["updated_at"]!r}')
        _check_privacy(sec.get('raw_text', ''), loc, errors)
        for block in sec.get('blocks') or []:
            if block.get('type') == 'image':
                _check_chart_asset(folder, block.get('src', ''), loc, errors)

    seen_updates: set[str] = set()
    for upd in company.get('updates') or []:
        loc = upd.get('source_file') or upd.get('slug')
        if upd['slug'] in seen_updates:
            errors.append(f'duplicate update slug: {upd["slug"]!r}')
        seen_updates.add(upd['slug'])
        if not _DATE_RE.match(upd['published_date']):
            errors.append(f'{loc}: date must be YYYY-MM-DD, got {upd["published_date"]!r}')
        if upd['impact'] not in VALID_IMPACTS:
            errors.append(f'{loc}: invalid impact {upd["impact"]!r}')
        if upd['update_type'] not in VALID_UPDATE_TYPES:
            errors.append(f'{loc}: invalid type {upd["update_type"]!r}')
        _check_privacy(upd.get('raw_text', ''), loc, errors)
        for block in upd.get('blocks') or []:
            if block.get('type') == 'image':
                _check_chart_asset(folder, block.get('src', ''), loc, errors)

    if not company.get('sections') and not company.get('updates'):
        errors.append('company must have at least one dossier section or update')

    return errors

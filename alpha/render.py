"""Safe HTML renderer for Alpha equity research blocks and tables."""
from __future__ import annotations

import html
import re
from collections.abc import Callable
from typing import Any
from urllib.parse import urlparse

from markupsafe import Markup

_INLINE_TOKEN_RE = re.compile(
    r'`([^`\n]+)`'
    r'|\[([^\]]+)\]\(([^)\s]+)\)'
    r'|(https?://[^\s<>\[\]()]+(?:\([^\s<>\[\]()]*\)[^\s<>\[\]()]*)*)'
)
_BOLD_RE = re.compile(r'\*\*([^*\n]+(?:\*(?!\*)[^*\n]+)*)\*\*')
_ITALIC_RE = re.compile(r'(?<!\w)\*(\S(?:[^*\n]*?\S)?)\*(?!\w)')
_ESCAPED_AST = '\x00ALPHA_AST\x00'

_NUM_CELL_RE = re.compile(
    r'^[+\-−(]?[$€£¥]?\s*\d[\d,.]*\s*(?:[BMTKx%]|pts)?\)?(?:\s*\([^)]+\))?$'
)
_MAX_NUM_CELL_LEN = 18
_DASH_TOKENS = frozenset({'—', '-', 'N/A', 'NM', ''})
_STATUS_HEADERS = frozenset({'source status', 'provenance', 'status', 'source_status'})
_STATUS_PILLS = {
    'verified': ('status-verified', 'Verified'),
    'verified-primary': ('status-verified', 'Verified'),
    'estimate': ('status-estimate', 'Estimate'),
    'secondary-estimate': ('status-estimate', 'Estimate'),
    'assumption': ('status-assumption', 'Assumption'),
    'derived': ('status-derived', 'Derived'),
}


def _safe_url(url: str) -> str | None:
    parsed = urlparse(url.strip())
    if parsed.scheme in ('http', 'https') and parsed.netloc:
        return url.strip()
    return None


def _format_plain_segment(text: str) -> str:
    protected = text.replace('\\*', _ESCAPED_AST)
    escaped = html.escape(protected, quote=True)
    escaped = _BOLD_RE.sub(r'<strong>\1</strong>', escaped)
    escaped = _ITALIC_RE.sub(r'<em>\1</em>', escaped)
    return escaped.replace(_ESCAPED_AST, '*')


def _split_trailing_punct(url: str) -> tuple[str, str]:
    trailing = ''
    while url and url[-1] in '.,;:!?"\'':
        trailing = url[-1] + trailing
        url = url[:-1]
    return url, trailing


def format_inline(text: str | None) -> Markup:
    """Safely render inline Markdown (**bold**, *italic*, `code`, safe links) to HTML."""
    raw = (text or '').strip()
    if not raw:
        return Markup('')

    parts: list[str] = []
    pos = 0
    for match in _INLINE_TOKEN_RE.finditer(raw):
        if match.start() > pos:
            parts.append(_format_plain_segment(raw[pos:match.start()]))

        code_txt, link_label, link_url, bare_url = match.groups()
        if code_txt is not None:
            parts.append(f'<code>{html.escape(code_txt, quote=True)}</code>')
        elif link_label is not None and link_url is not None:
            safe = _safe_url(link_url)
            label_html = _format_plain_segment(link_label)
            if safe:
                parts.append(
                    f'<a href="{html.escape(safe, quote=True)}" '
                    f'target="_blank" rel="noopener noreferrer">{label_html}</a>'
                )
            else:
                parts.append(label_html)
        elif bare_url is not None:
            clean_url, trailing = _split_trailing_punct(bare_url)
            safe = _safe_url(clean_url)
            if safe:
                escaped_url = html.escape(safe, quote=True)
                parts.append(
                    f'<a href="{escaped_url}" target="_blank" rel="noopener noreferrer">{escaped_url}</a>'
                    f'{html.escape(trailing, quote=True)}'
                )
            else:
                parts.append(_format_plain_segment(bare_url))

        pos = match.end()

    if pos < len(raw):
        parts.append(_format_plain_segment(raw[pos:]))

    return Markup(''.join(parts))


def _render_list_item(item: Any) -> str:
    if isinstance(item, dict):
        main_html = str(format_inline(str(item.get('text') or '')))
        subs = item.get('sub') or []
        if subs:
            sub_html = ''.join(f'<li>{format_inline(str(sub))}</li>' for sub in subs)
            return f'<li>{main_html}<ul>{sub_html}</ul></li>'
        return f'<li>{main_html}</li>'
    return f'<li>{format_inline(str(item))}</li>'


def _is_numeric_cell(cell: str) -> bool:
    plain = cell.replace('**', '').replace('*', '').strip()
    if not plain or len(plain) > _MAX_NUM_CELL_LEN:
        return False
    return bool(_NUM_CELL_RE.match(plain))


def _should_stack_on_mobile(header: list[str], rows: list[list[str]]) -> bool:
    """Stack wide prose/narrative tables into cards on narrow mobile viewports."""
    if not header or not rows:
        return False
    if not all(str(h).strip() for h in header):
        return False
    ncols = len(header)
    all_cells = [str(c).strip() for r in rows for c in r]
    max_len = max((len(c) for c in all_cells), default=0)
    if ncols == 2:
        return max_len >= 100
    if not (3 <= ncols <= 6) or max_len < 55:
        return False
    non_first = [str(c).strip() for r in rows for c in r[1:]]
    short_num = sum(
        1
        for c in non_first
        if _is_numeric_cell(c) or c.replace('**', '').replace('*', '').strip() in _DASH_TOKENS
    )
    return (short_num / max(1, len(non_first))) < 0.72


def _render_table_cell(
    cell: str,
    header_name: str,
    align: str,
    *,
    prose_cls: str = '',
    data_label: str = '',
) -> str:
    clean = cell.strip()
    norm_hdr = header_name.strip().lower()
    label_attr = f' data-label="{html.escape(data_label.strip(), quote=True)}"' if data_label else ''
    if norm_hdr in _STATUS_HEADERS:
        key = clean.replace('**', '').replace('*', '').strip().lower()
        if key in _STATUS_PILLS:
            cls, label = _STATUS_PILLS[key]
            return f'<td{label_attr}><span class="status-pill {cls}">{html.escape(label)}</span></td>'

    cls_names: list[str] = []
    if align == 'right' or _is_numeric_cell(clean):
        cls_names.append('num')
    elif align == 'center':
        cls_names.append('center')
    if prose_cls and 'num' not in cls_names:
        cls_names.append(prose_cls)

    attr = f' class="{" ".join(cls_names)}"' if cls_names else ''
    return f'<td{attr}{label_attr}>{format_inline(clean)}</td>'


def _chart_name_from_src(src: str) -> str | None:
    if not src.startswith('charts/'):
        return None
    name = src[len('charts/'):]
    if not name or '/' in name or '..' in name:
        return None
    return name


def render_block(
    block: dict[str, Any],
    chart_url_fn: Callable[[str], str] | None = None,
    image_meta: dict[str, dict[str, Any]] | None = None,
) -> Markup:
    """Render a single parsed Alpha block into escaped, semantic HTML."""
    btype = block.get('type')
    if btype == 'h':
        level = int(block.get('level') or 3)
        level = max(2, min(4, level))
        return Markup(f'<h{level}>{format_inline(block.get("text"))}</h{level}>')

    if btype == 'p':
        return Markup(f'<p>{format_inline(block.get("text"))}</p>')

    if btype == 'quote':
        return Markup(f'<blockquote class="alpha-quote">{format_inline(block.get("text"))}</blockquote>')

    if btype == 'hr':
        return Markup('<hr class="alpha-rule">')

    if btype in ('ul', 'ol'):
        items_html = ''.join(_render_list_item(it) for it in block.get('items') or [])
        return Markup(f'<{btype} class="alpha-list">{items_html}</{btype}>')

    if btype == 'table':
        header = block.get('header') or []
        aligns = block.get('align') or ['left'] * len(header)
        rows = block.get('rows') or []
        ncols = max([len(header), *(len(r) for r in rows)], default=0)
        is_num_cols: list[bool] = []
        prose_classes: list[str] = []
        for idx in range(ncols):
            col_align = aligns[idx] if idx < len(aligns) else 'left'
            is_num_col = col_align == 'right' or (
                bool(rows)
                and any(idx < len(r) and _is_numeric_cell(r[idx]) for r in rows)
                and all(_is_numeric_cell(r[idx]) for r in rows[:5] if idx < len(r) and r[idx].strip() not in ('', '—'))
            )
            is_num_cols.append(is_num_col)
            col_max = max((len(str(r[idx]).strip()) for r in rows if idx < len(r)), default=0)
            if is_num_col or col_max < 45:
                prose_classes.append('')
            elif col_max >= 110:
                prose_classes.append('cell-prose cell-prose-lg')
            else:
                prose_classes.append('cell-prose')

        stack = _should_stack_on_mobile(header, rows)
        head_cells = []
        for idx, h_text in enumerate(header):
            col_align = aligns[idx] if idx < len(aligns) else 'left'
            is_num_col = is_num_cols[idx] if idx < len(is_num_cols) else False
            th_classes: list[str] = []
            if is_num_col:
                th_classes.append('num')
            elif col_align == 'center':
                th_classes.append('center')
            if idx < len(prose_classes) and prose_classes[idx]:
                th_classes.append(prose_classes[idx])
            attr = f' class="{" ".join(th_classes)}"' if th_classes else ''
            head_cells.append(f'<th{attr}>{format_inline(h_text)}</th>')
        head_html = f'<thead><tr>{"".join(head_cells)}</tr></thead>' if header else ''

        body_rows: list[str] = []
        for row in rows:
            cells_html = []
            for idx, cell in enumerate(row):
                hdr_name = header[idx] if idx < len(header) else ''
                col_align = aligns[idx] if idx < len(aligns) else 'left'
                prose_cls = prose_classes[idx] if idx < len(prose_classes) else ''
                cells_html.append(
                    _render_table_cell(
                        cell,
                        hdr_name,
                        col_align,
                        prose_cls=prose_cls,
                        data_label=hdr_name if stack else '',
                    )
                )
            body_rows.append(f'<tr>{"".join(cells_html)}</tr>')
        body_html = f'<tbody>{"".join(body_rows)}</tbody>'
        wrap_cls = 'table-wrap responsive-table-wrap' if stack else 'table-wrap'
        tbl_cls = 'alpha-table responsive-stack-table' if stack else 'alpha-table'
        return Markup(f'<div class="{wrap_cls}"><table class="{tbl_cls}">{head_html}{body_html}</table></div>')

    if btype == 'image':
        src = str(block.get('src') or '')
        caption = str(block.get('caption') or '')
        name = _chart_name_from_src(src)
        if not name:
            return Markup('')
        url = chart_url_fn(name) if chart_url_fn else f'/charts/{name}'
        meta = (image_meta or {}).get(name) or {}
        if meta.get('storage_key'):
            url = f'{url}?v={meta["storage_key"][:12]}'
        dims = ''
        if meta.get('width') and meta.get('height'):
            dims = f' width="{int(meta["width"])}" height="{int(meta["height"])}"'
        esc_url = html.escape(url, quote=True)
        esc_cap = html.escape(caption, quote=True)
        figcap = f'<figcaption>{format_inline(caption)}</figcaption>' if caption else ''
        return Markup(
            f'<figure class="alpha-figure">'
            f'<button type="button" class="alpha-chart-trigger" '
            f'data-chart-src="{esc_url}" data-chart-caption="{esc_cap}" '
            f'aria-label="Zoom chart: {esc_cap}">'
            f'<img src="{esc_url}" alt="{esc_cap}" loading="lazy"{dims}>'
            f'</button>'
            f'{figcap}'
            f'</figure>'
        )

    return Markup('')


def render_blocks(
    blocks: list[dict[str, Any]],
    chart_url_fn: Callable[[str], str] | None = None,
    image_meta: dict[str, dict[str, Any]] | None = None,
) -> Markup:
    """Render a list of parsed blocks into safe HTML."""
    return Markup('\n'.join(str(render_block(b, chart_url_fn, image_meta)) for b in blocks or []))

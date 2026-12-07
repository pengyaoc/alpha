from alpha.render import format_inline, render_block, render_blocks


def test_format_inline_escapes_html_and_blocks_unsafe_links():
    html = str(
        format_inline(
            '<script>alert(1)</script> [10-K](https://sec.gov/nvda) '
            'and [bad](javascript:alert(1)) plus `code` and **bold** and *italic*.'
        )
    )
    assert '<script>' not in html
    assert '&lt;script&gt;alert(1)&lt;/script&gt;' in html
    assert '<a href="https://sec.gov/nvda" target="_blank" rel="noopener noreferrer">10-K</a>' in html
    assert 'javascript:' not in html
    assert 'bad' in html
    assert '<code>code</code>' in html
    assert '<strong>bold</strong>' in html
    assert '<em>italic</em>' in html


def test_format_inline_preserves_literal_asterisks_and_autolinks_bare_urls():
    html = str(format_inline('Mark A. Stevens (2008\\*) and bare https://nvidia.com/ir?a=1&b=2.'))
    assert '2008*' in html
    assert '<a href="https://nvidia.com/ir?a=1&amp;b=2" target="_blank" rel="noopener noreferrer">https://nvidia.com/ir?a=1&amp;b=2</a>.' in html

    # Unbalanced trailing asterisk should stay literal rather than swallowing rest of text
    footnote = str(format_inline('2008* note and **bold** text'))
    assert '2008*' in footnote
    assert '<strong>bold</strong>' in footnote


def test_render_block_handles_nested_lists_and_quotes():
    ol = render_block({
        'type': 'ol',
        'items': [
            {'text': 'First **driver**', 'sub': ['Sub A', 'Sub B']},
            'Second driver',
        ],
    })
    assert '<ol class="alpha-list">' in str(ol)
    assert '<li>First <strong>driver</strong><ul><li>Sub A</li><li>Sub B</li></ul></li>' in str(ol)
    assert '<li>Second driver</li>' in str(ol)


def test_render_block_table_adds_numeric_classes_and_provenance_pills():
    table = render_block({
        'type': 'table',
        'header': ['Metric', 'FY2027E', 'Growth', 'Source status'],
        'rows': [
            ['Revenue', '$423.6B', '+96.2%', 'Verified'],
            ['FY28E EPS', '$17.72', '—', 'Derived'],
            ['Margin assumption', '(4.5%)', '−1.2 pts', 'Assumption'],
        ],
    })
    s = str(table)
    assert '<div class="table-wrap"><table class="alpha-table">' in s
    assert '<td class="num">$423.6B</td>' in s
    assert '<td class="num">+96.2%</td>' in s
    assert '<td class="num">(4.5%)</td>' in s
    assert '<span class="status-pill status-verified">Verified</span>' in s
    assert '<span class="status-pill status-derived">Derived</span>' in s
    assert '<span class="status-pill status-assumption">Assumption</span>' in s


def test_render_block_table_stacks_prose_tables_and_wraps_long_numeric_notes():
    narrative = str(
        render_block({
            'type': 'table',
            'header': ['Date', 'Development', 'Stock reaction (close)', 'Primary source'],
            'rows': [
                [
                    'Nov 22-23, 2026',
                    'Board reinstated Jen-Hsun Huang as President, CEO, and Director effective immediately.',
                    '$165.05 (+31.5% on Nov 23)',
                    'Form 8-K (Nov 22, 2026)',
                ],
                [
                    'Dec 4, 2026',
                    'Filed Form 12b-25 extending Q3 Form 10-Q deadline to Dec 9 and reviewing Taiwan shipments.',
                    '$138.81 (-7.81% on Dec 4; -8.0% vs. Nov 18)',
                    'Form 12b-25 (Dec 4, 2026)',
                ],
            ],
        })
    )
    assert '<div class="table-wrap responsive-table-wrap"><table class="alpha-table responsive-stack-table">' in narrative
    assert 'data-label="Development"' in narrative
    assert 'data-label="Stock reaction (close)"' in narrative
    assert 'cell-prose' in narrative
    assert '<td class="num"' not in narrative

    numeric = str(
        render_block({
            'type': 'table',
            'header': ['WACC \\ g', '2.5%', '3.0%', '3.5%'],
            'rows': [
                ['12.0%', '$244', '$262', '$284'],
                ['12.5%', '$226', '$230', '$250'],
            ],
        })
    )
    assert '<div class="table-wrap"><table class="alpha-table">' in numeric
    assert 'responsive-stack-table' not in numeric
    assert '<td class="num"' in numeric


def test_render_blocks_renders_chart_figure_with_version_and_dimensions():
    blocks = [
        {'type': 'h', 'level': 3, 'text': 'Revenue'},
        {'type': 'image', 'src': 'charts/fig1.png', 'caption': 'Figure 1: Revenue Trajectory'},
    ]
    image_meta = {
        'fig1.png': {'storage_key': 'abcdef1234567890abcdef', 'width': 1600, 'height': 900},
    }
    html = str(
        render_blocks(
            blocks,
            chart_url_fn=lambda name: f'/alpha/nvda/charts/{name}',
            image_meta=image_meta,
        )
    )
    assert '<h3>Revenue</h3>' in html
    assert 'src="/alpha/nvda/charts/fig1.png?v=abcdef123456"' in html
    assert 'data-chart-src="/alpha/nvda/charts/fig1.png?v=abcdef123456"' in html
    assert 'data-chart-caption="Figure 1: Revenue Trajectory"' in html
    assert 'width="1600" height="900"' in html
    assert '<figcaption>Figure 1: Revenue Trajectory</figcaption>' in html


def test_status_pill_normalises_provenance_values():
    from alpha.render import status_pill

    assert 'status-estimate' in status_pill('secondary-estimate')
    assert 'status-verified' in status_pill('**Verified-primary**')
    assert status_pill('something else') is None

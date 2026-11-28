const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const source = fs.readFileSync(path.join(__dirname, '../frontend/app.js'), 'utf8');

function harness(data = {}) {
    const elements = {};
    const element = () => ({ children: [], innerHTML: '', textContent: '', appendChild(child) { this.children.push(child); } });
    const context = vm.createContext({
        document: {
            addEventListener() {},
            getElementById(id) { return elements[id] ||= element(); },
            createElement: element
        },
        fetch: async () => ({ json: async () => data }),
        console
    });
    vm.runInContext(source, context);
    return { context, elements };
}

test('transaction payload is escaped, not interpreted as HTML', () => {
    const { context, elements } = harness();
    context.renderTransactions([{ date: '2026-01-01', category: '<img src=x onerror=alert(1)>', description: '<svg onload=alert(1)>', type: 'income', amount: 10 }]);
    const html = elements['transaction-rows'].children[0].innerHTML;
    assert.ok(!html.includes('<img') && !html.includes('<svg'));
    assert.ok(html.includes('&lt;img') && html.includes('&lt;svg'));
});

test('rupee amounts use Indian grouping without changing ledger values', () => {
    const { context, elements } = harness();
    assert.equal(context.formatINR(1234567.5), '₹12,34,567.50');
    assert.equal(context.formatINR(1234567, true), '₹12,34,567');
    context.renderTransactions([{ date: '2026-01-01', category: 'Sales', description: 'Demo', type: 'income', amount: 1234567.5 }]);
    assert.ok(elements['transaction-rows'].children[0].innerHTML.includes('+₹12,34,567.50'));
});

test('audit payload and checklist are escaped', async () => {
    const marker = '<img src=x onerror=alert(1)>';
    const { context, elements } = harness({
        checklist: [{ standard_prong: marker, status: marker, metric_name: marker, details: marker }],
        recent_logs: [{ timestamp: '2026-01-01', level: 'WARNING', module: 'ETL', message: marker, details: marker }]
    });
    await context.fetchAuditData();
    for (const id of ['nist-grid', 'logs-console-box']) {
        assert.ok(!elements[id].children[0].innerHTML.includes('<img'));
        assert.ok(elements[id].children[0].innerHTML.includes('&lt;img'));
    }
});

test('escape handles all HTML delimiter characters', () => {
    const { context } = harness();
    assert.equal(context.escapeHTML('&<>"\''), '&amp;&lt;&gt;&quot;&#39;');
});

test('chat user input uses textContent', () => {
    const { context, elements } = harness();
    context.appendChatMessage('<img src=x onerror=alert(1)>', 'outgoing');
    const bubble = elements['chat-history-box'].children[0].children[0];
    assert.equal(bubble.innerHTML, '');
    assert.equal(bubble.textContent, '<img src=x onerror=alert(1)>');
});

test('no remote asset URLs or inline event handlers', () => {
    const html = fs.readFileSync(path.join(__dirname, '../frontend/index.html'), 'utf8');
    assert.ok(!/(?:src|href)="https?:\/\//.test(html));
    assert.ok(!/\son(?:click|keydown)=/.test(html));
    assert.ok(source.includes('const API_BASE = "/api"'));
});

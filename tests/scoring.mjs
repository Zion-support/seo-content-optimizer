import { readFileSync } from 'node:fs';
import assert from 'node:assert/strict';
import test from 'node:test';
import { runInNewContext } from 'node:vm';

const source = path => readFileSync(new URL('../' + path, import.meta.url), 'utf8');
const script = source('assets/optimizer.js');
const locales = {
  en: { page: 'index.html', lang: 'en', dir: '' },
  pt: { page: 'pt/index.html', lang: 'pt-BR', dir: 'pt/' },
  es: { page: 'es/index.html', lang: 'es', dir: 'es/' },
  fr: { page: 'fr/index.html', lang: 'fr', dir: 'fr/' },
  de: { page: 'de/index.html', lang: 'de', dir: 'de/' },
};
const app = 'https://ziontechgroup.com/seo-content-optimizer/';
const englishContact = '\n\nFull SEO audit of your site: commercial@ziontechgroup.com';
const samples = [
  { name: 'empty input', keyword: '', body: '', words: 1, hits: 0, density: '0.0', points: 40, tips: ['densityLow', 'short', 'links'] },
  { name: 'case-insensitive substring', keyword: 'Cat', body: 'cat CATCH http', words: 3, hits: 2, density: '66.7', points: 60, tips: ['densityHigh', 'short'] },
  { name: 'preserve whitespace counting', keyword: 'alpha', body: ' alpha ', words: 3, hits: 1, density: '33.3', points: 40, tips: ['densityHigh', 'short', 'links'] },
  { name: 'no keyword and literal http indicator', keyword: '', body: 'hello httpish', words: 2, hits: 0, density: '0.0', points: 60, tips: ['densityLow', 'short'] },
  { name: 'density at 0.5', keyword: 'key', body: ['key', ...Array(198).fill('word'), 'https://example.invalid'].join(' '), words: 200, hits: 1, density: '0.5', points: 80, tips: ['short'] },
  { name: 'density at 3.0', keyword: 'key', body: [...Array(3).fill('key'), ...Array(96).fill('word'), 'https://example.invalid'].join(' '), words: 100, hits: 3, density: '3.0', points: 80, tips: ['short'] },
  { name: 'density rounds before thresholds', keyword: 'key', body: ['key', ...Array(200).fill('word'), 'http'].join(' '), words: 202, hits: 1, density: '0.5', points: 80, tips: ['short'] },
  { name: 'at the length cutoff with no alerts', keyword: 'key', body: [...Array(3).fill('key'), ...Array(296).fill('word'), 'http'].join(' '), words: 300, hits: 3, density: '1.0', points: 100, tips: [] },
];

function calculate(copy, example) {
  let run;
  const output = { textContent: '' };
  Object.defineProperty(output, 'innerHTML', { set() { assert.fail('results must be text-only'); } });
  const elements = {
    'seo-copy': { textContent: JSON.stringify(copy) },
    run: { addEventListener(name, fn) { assert.equal(name, 'click'); run = fn; } },
    k: { value: example.keyword },
    t: { value: example.body },
    out: output,
  };
  runInNewContext(script, {
    document: { getElementById(id) { assert.ok(Object.hasOwn(elements, id), id); return elements[id]; } },
    fetch() { assert.fail('no network'); },
    localStorage: { setItem() { assert.fail('no persistence'); } },
  });
  assert.equal(output.textContent, '');
  run();
  assert.equal(elements.k.value, example.keyword);
  assert.equal(elements.t.value, example.body);
  return output.textContent;
}

for (const [locale, { page, lang, dir }] of Object.entries(locales)) {
  const html = source(page);
  const copy = JSON.parse(html.split('<script id="seo-copy" type="application/json">')[1].split('</script>')[0]);
  test(lang + ': native language links, local inputs and accessible output', () => {
    assert.ok(html.includes('<html lang="' + lang + '">'));
    assert.ok(html.includes('<link rel="canonical" href="' + app + dir + '">'));
    assert.equal(html.match(/aria-current="page"/g).length, 1);
    assert.ok(html.includes('<label for="k">') && html.includes('<label for="t">'));
    assert.ok(html.includes('<button id="run" type="button">'));
    assert.ok(html.includes('id="out" role="status" aria-live="polite"'));
    assert.ok(html.includes('/zion-app-network/directory-' + locale + '.html" hreflang="' + lang + '"'));
    assert.doesNotMatch(html, /<form\b|\sonclick=/);
    const discovery = 'https://ziontechgroup.com/' + locale + '/discovery/#dq';
    assert.ok(html.includes('id="free-discovery" href="' + discovery + '" lang="' + lang + '" hreflang="' + lang + '"'));
    assert.ok(source('README.md').includes(discovery));
    assert.ok(source('README.md').includes(app + dir));
    for (const x of Object.values(locales)) {
      assert.ok(html.includes('hreflang="' + x.lang + '" href="' + app + x.dir + '">'));
      const href = (dir ? '../' : '') + (x.dir || (dir ? '' : './'));
      assert.equal(new URL(href, app + dir).href, app + x.dir);
      assert.ok(html.includes('href="' + href + '" lang="' + x.lang + '"'));
    }
  });
  for (const row of samples) {
    test(lang + ': ' + row.name, () => {
      const result = calculate(copy, row);
      assert.deepEqual(result.split('\n'), [
        copy.words + ': ' + row.words,
        copy.hits + ': ' + row.hits + ' (' + row.density + '%)',
        copy.score + ': ' + row.points + '/100',
        '',
        copy.recs + ':',
        ...(row.tips.length ? row.tips.map(tip => '• ' + copy[tip]) : ['• ' + copy.good]),
        '',
        copy.contact + ' commercial@ziontechgroup.com',
      ]);
      if (locale === 'en' && row.name === 'empty input') {
        assert.equal(result, 'Words: 1\nKeyword occurrences: 0 (0.0%)\nScore: 40/100\n\nRecommendations:\n• Increase keyword usage\n• Add content: aim for 600+ words\n• Add internal/external links' + englishContact);
      }
    });
  }
}

(() => {
  const copy = JSON.parse(document.getElementById('seo-copy').textContent);
  document.getElementById('run').addEventListener('click', () => {
    const k = document.getElementById('k').value.toLowerCase();
    const t = document.getElementById('t').value.toLowerCase();
    // Keep the legacy substring and whitespace-based heuristics unchanged.
    const w = t.split(/\s+/).length;
    const c = k ? t.split(k).length - 1 : 0;
    const d = w ? ((c / w) * 100).toFixed(1) : 0;
    const tips = [];
    if (d < 0.5) { tips.push(copy.densityLow); }
    if (d > 3) { tips.push(copy.densityHigh); }
    if (w < 300) { tips.push(copy.short); }
    if (!t.includes('http')) { tips.push(copy.links); }
    document.getElementById('out').textContent = [
      copy.words + ': ' + w,
      copy.hits + ': ' + c + ' (' + d + '%)',
      copy.score + ': ' + Math.max(0, 100 - tips.length * 20) + '/100',
      '',
      copy.recs + ':',
      tips.length ? tips.map(tip => '• ' + tip).join('\n') : '• ' + copy.good,
      '',
      copy.contact + ' commercial@ziontechgroup.com',
    ].join('\n');
  });
})();

import assert from 'node:assert/strict';
import test from 'node:test';
import { createElement as h } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { createServer } from 'vite';

test('Comparaison et messagerie sans navigateur', async () => {
  const vite = await createServer({ configFile: false, appType: 'custom',
    server: { middlewareMode: true, hmr: false }, esbuild: { jsx: 'automatic' },
    optimizeDeps: { noDiscovery: true } });
  try {
    const { Comparison } = await vite.ssrLoadModule('/src/components/Selections.jsx');
    const { Thread } = await vite.ssrLoadModule('/src/components/Messages.jsx');
    const rows = [null, 0].map((amount, id) => ({
      id, title: 'Projet ' + id, sector: 'Santé', region: 'Oriental',
      stage: 'Prototype', target_amount_dh: amount,
    }));
    const html = renderToStaticMarkup(h(Comparison, { rows }));
    assert.match(html, /Non spécifié<\/td>.*0 DH<\/td>/);
    assert.match(html, /Projet 0.*Projet 1/);
    for (const status of ['pending', 'rejected', 'accepted']) {
      const markup = renderToStaticMarkup(h(Thread, { request: { id: 'req', status } }));
      assert.equal(markup.includes('Ouvrir la discussion'), status === 'accepted');
    }
  } finally {
    await vite.close();
  }
});

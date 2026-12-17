import assert from 'node:assert/strict';
import test from 'node:test';
import { createElement as h } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { createServer } from 'vite';

test('Le mode public ignore le dossier actif et ne transmet aucun identifiant privé', async t => {
  const vite = await createServer({ configFile: false, appType: 'custom',
    server: { middlewareMode: true, hmr: false, ws: false }, esbuild: { jsx: 'automatic' },
    optimizeDeps: { noDiscovery: true } });
  try {
    const { default: Panel } = await vite.ssrLoadModule('/src/components/ChatPanel.jsx');
    const { api } = await vite.ssrLoadModule('/src/api.js');
    const project = { id: 'private-id', title: 'Projet confidentiel', is_authorized: true,
      document: { id: 'doc', processing_status: 'completed', file_name: 'privé.pdf' } };
    const user = { id: 'owner', full_name: 'Porteur' };
    const render = (mode, identity, selected = project) => renderToStaticMarkup(h(Panel, {
      mode, user: identity, project: selected, projects: [project], initialThread: 'private-thread',
    }));
    for (const person of [null, user]) {
      const html = render('public', person);
      assert.match(html, /Question publique/);
      assert.doesNotMatch(html, /Projet confidentiel|privé.pdf|private-thread|private-id/);
    }
    assert.match(render('private', null), /Se connecter/);
    assert.doesNotMatch(render('private', null), /Projet confidentiel|privé.pdf/);
    assert.match(render('private', user), /privé.pdf/);
    assert.doesNotMatch(render('private', user), /Question publique/);
    assert.match(render('private', user, { ...project, is_authorized: false }), /Assistant indisponible/);

    t.mock.method(globalThis, 'fetch', async (url, options) => {
      assert.equal(url, '/api/assistant/public');
      assert.equal(options.credentials, 'omit');
      assert.equal(options.headers.Authorization, undefined);
      assert.deepEqual(JSON.parse(options.body), { question: 'Et à Fès ?', previous: 'Projets AgriTech' });
      return Response.json({ mode: 'groq_public', projects: [] });
    });
    await api.askPublic('Et à Fès ?', 'Projets AgriTech');
    assert.equal(globalThis.fetch.mock.callCount(), 1);
  } finally { await vite.close(); }
});

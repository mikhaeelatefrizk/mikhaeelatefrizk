// Exercise the pinned companion itself in a synthetic directory. Never use an account or network.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { existsSync } from 'node:fs';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';

const [, , mode, checkout, root] = process.argv;
assert.ok(['create', 'inspect'].includes(mode));
const source = path => pathToFileURL(join(checkout, path)).href;
globalThis.fetch = () => { throw new Error('This exercise runs offline'); };
const { createBucket, createDB } = await import(source('companion/storage.mjs'));
const { handleApi, PART_SIZE } = await import(source('lib/core.mjs'));
const { uploadFile } = await import(source('lib/upload-client.mjs'));
const filename = join(root, 'research.sqlite');
assert.equal(existsSync(filename), mode === 'inspect');
const db = createDB(filename, join(checkout, 'drizzle'));
const bucket = createBucket(join(root, 'files'));
const hash = bytes => createHash('sha256').update(bytes).digest('hex');

function send(url, options, userId = 'local') {
  return handleApi(new Request('https://fixture.invalid' + url, options), {
    db, bucket, user: { userId }, local: true,
  });
}

async function call(route, data, method = data ? 'POST' : 'GET') {
  const result = await send('/api/' + route, {
    method, body: JSON.stringify(data), headers: { 'Content-Type': 'application/json' },
  });
  assert.ok(result.ok, 'Unexpected response ' + result.status);
  return result.json();
}

// All files and decisions are invented. One file crosses a multipart boundary.
const title = 'Railway exercise · مواعيد القطارات';
const files = new Map([
  ['platforms.csv', Buffer.from('stop,platform\nالوادي,3\nRiverside,2\n')],
  ['two-parts.bin', Buffer.concat([Buffer.alloc(PART_SIZE, 70), Buffer.from('Last stop · النهاية')])],
]);
const refs = Array.from({ length: 12 }, (_, i) => ({
  title: 'Transit bulletin ' + Math.floor(i / 2),
  doi: '10.9999/train-' + i, year: 2020 + i % 2,
  decision: i % 2 ? 'exclude' : 'include', stage: 'full_text',
  reason: (i % 2 ? 'منصة فقط ' : 'Weekend departures ') + i,
}));
const note = id => 'الوقت [S:' + id + ', p. 7] and literal `[S:sample]`';

async function create() {
  const { id } = await call('projects', { title });
  for (const { title, doi, year, decision, stage, reason } of refs) {
    const [source] = await call('projects/' + id + '/sources', { title, doi, year });
    await call('sources/' + source.id, { decision, stage, reason }, 'PATCH');
    if (doi === refs[0].doi) await call('projects/' + id + '/notes', { content: note(source.id) });
  }
  for (const [name, bytes] of files) {
    await uploadFile({ project: id, file: new File([bytes], name), fetcher: send });
  }
}

async function inspect() {
  assert.equal(db.raw.prepare('PRAGMA integrity_check').get().integrity_check, 'ok');
  assert.equal(db.raw.prepare('PRAGMA foreign_key_check').all().length, 0);
  const projects = await call('projects');
  assert.equal(projects.length, 1);
  assert.equal(projects[0].title, title);
  const path = 'projects/' + projects[0].id;
  const project = await call(path);
  assert.equal(project.sources.length, refs.length);
  const byDoi = new Map(project.sources.map(s => [s.doi, s]));
  for (const ref of refs) {
    const saved = byDoi.get(ref.doi);
    for (const [key, value] of Object.entries(ref)) assert.equal(saved[key], value, key);
  }
  assert.equal(project.notes.length, 1);
  assert.equal(project.notes[0].content, note(byDoi.get(refs[0].doi).id));
  assert.equal(project.files.length, files.size);
  const originals = [];
  for (const [name, raw] of files) {
    const file = project.files.find(x => x.name === name);
    assert.equal(file.status, 'stored');
    const route = '/api/files/' + file.id;
    const response = await send(route, {});
    assert.equal(response.status, 200);
    assert.equal(hash(Buffer.from(await response.arrayBuffer())), hash(raw));
    assert.equal((await send(route, {}, 'other')).status, 404);
    originals.push([file.id, hash(raw)]);
  }
  const exported = '/api/' + path + '/export';
  assert.equal((await send(exported, {})).status, 200);
  assert.equal((await send(exported, {}, 'other')).status, 404);
  const identity = [projects[0].id, refs.map(r => byDoi.get(r.doi).id), project.notes[0].content, originals];
  return {
    cases: refs.length, attachments: files.size, bytes: [...files.values()].reduce((n, x) => n + x.length, 0),
    identity: hash(JSON.stringify(identity)), sqlite: 'ok', other_owner_files_and_export_denied: true,
  };
}

try {
  if (mode === 'create') await create();
  console.log(JSON.stringify(await inspect()));
} finally {
  db.close();
}

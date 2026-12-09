import assert from 'node:assert/strict';
import { registerHooks } from 'node:module';
import { test } from 'node:test';

registerHooks({
  resolve(specifier, context, next) {
    if (specifier.startsWith('.') && !specifier.endsWith('.ts') && !specifier.endsWith('.mjs')) {
      return next(`${specifier}.ts`, context);
    }
    return next(specifier, context);
  },
});

globalThis.__APPLICATION_INFO__ = { title: 'test-app', version: '0.1.0' };

const { ApiError, getJSON, requestVoid, sendJSON } = await import('../src/api/client.ts');

function mockFetch(context, handler) {
  const original = globalThis.fetch;
  globalThis.fetch = handler;
  context.after(() => {
    globalThis.fetch = original;
  });
}

test('getJSON parses JSON response and sends Accept header', async (context) => {
  let capturedInit;
  mockFetch(context, async (_url, init) => {
    capturedInit = init;
    return new Response(JSON.stringify({ message: 'Hello World' }), {
      status: 200,
      headers: { 'Content-Type': 'application/json' },
    });
  });

  const data = await getJSON('/api/v1/hello');
  assert.deepEqual(data, { message: 'Hello World' });
  assert.equal(capturedInit.method, 'GET');
  assert.equal(capturedInit.headers.get('accept'), 'application/json');
});

test('sendJSON serializes JSON body and sets Content-Type header', async (context) => {
  let capturedInit;
  mockFetch(context, async (_url, init) => {
    capturedInit = init;
    return new Response(JSON.stringify({ id: 42 }), {
      status: 201,
      headers: { 'Content-Type': 'application/json' },
    });
  });

  const created = await sendJSON('/api/v1/items', 'POST', { name: 'demo' });
  assert.deepEqual(created, { id: 42 });
  assert.equal(capturedInit.method, 'POST');
  assert.equal(capturedInit.headers.get('content-type'), 'application/json');
  assert.equal(capturedInit.body, JSON.stringify({ name: 'demo' }));
});

test('requestVoid accepts 204 No Content and serializes JSON body when provided', async (context) => {
  let capturedInit;
  mockFetch(context, async (_url, init) => {
    capturedInit = init;
    return new Response(null, { status: 204 });
  });
  const result = await requestVoid('/api/v1/items/1', {
    method: 'POST',
    body: { archive: true },
  });
  assert.equal(result, undefined);
  assert.equal(capturedInit.method, 'POST');
  assert.equal(capturedInit.headers.get('content-type'), 'application/json');
  assert.equal(capturedInit.body, JSON.stringify({ archive: true }));
});

test('sendJSON rejects empty 204 response with INVALID_JSON', async (context) => {
  mockFetch(context, async () => new Response(null, { status: 204 }));
  await assert.rejects(
    () => sendJSON('/api/v1/items/1', 'DELETE'),
    (error) => error instanceof ApiError && error.status === 204 && error.code === 'INVALID_JSON',
  );
});

for (const invalidTimeout of [0, -1, Number.NaN, Number.POSITIVE_INFINITY]) {
  test(`rejects invalid timeoutSeconds=${invalidTimeout} before calling fetch`, async (context) => {
    let called = false;
    mockFetch(context, async () => {
      called = true;
      return new Response('{}', { status: 200 });
    });
    await assert.rejects(
      () => sendJSON('/api/v1/items', 'POST', { a: 1 }, { timeoutSeconds: invalidTimeout }),
      (error) => error instanceof RangeError,
    );
    assert.equal(called, false);
  });
}

test('parses 422 validation details and falls back to traceparent header', async (context) => {
  mockFetch(
    context,
    async () =>
      new Response(
        JSON.stringify({
          code: 'VALIDATION_ERROR',
          message: '请求参数无效',
          details: [{ field: 'body.name', message: '不能为空' }],
          trace_id: '4bf92f3577b34da6a3ce929d0e0e4736',
        }),
        { status: 422, headers: { 'Content-Type': 'application/json' } },
      ),
  );

  await assert.rejects(
    () => sendJSON('/api/v1/items', 'POST', { name: '' }),
    (error) => {
      assert.ok(error instanceof ApiError);
      assert.equal(error.status, 422);
      assert.equal(error.code, 'VALIDATION_ERROR');
      assert.equal(error.traceId, '4bf92f3577b34da6a3ce929d0e0e4736');
      assert.deepEqual(error.details, [{ field: 'body.name', message: '不能为空' }]);
      return true;
    },
  );

  mockFetch(
    context,
    async () =>
      new Response('Bad Gateway', {
        status: 502,
        headers: {
          traceparent: '00-0123456789abcdef0123456789abcdef-00f067aa0ba902b7-00',
        },
      }),
  );

  await assert.rejects(
    () => getJSON('/api/v1/hello'),
    (error) => {
      assert.ok(error instanceof ApiError);
      assert.equal(error.status, 502);
      assert.equal(error.code, 'HTTP_ERROR');
      assert.equal(error.traceId, '0123456789abcdef0123456789abcdef');
      assert.deepEqual(error.details, []);
      return true;
    },
  );
});

test('distinguishes timeout from caller AbortSignal cancellation', async (context) => {
  mockFetch(
    context,
    (_url, init) =>
      new Promise((_resolve, reject) => {
        init.signal.addEventListener('abort', () =>
          reject(init.signal.reason ?? new Error('aborted')),
        );
      }),
  );

  await assert.rejects(
    () => sendJSON('/api/v1/slow', 'POST', { a: 1 }, { timeoutSeconds: 0.02 }),
    (error) => error instanceof ApiError && error.code === 'TIMEOUT' && error.status === 0,
  );

  const caller = new AbortController();
  const reason = new Error('user cancelled');
  const pending = getJSON('/api/v1/slow', caller.signal);
  caller.abort(reason);
  await assert.rejects(
    () => pending,
    (error) => error === reason,
  );
});

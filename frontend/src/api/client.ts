import { clientConfig } from '../config';

export interface ApiErrorDetail {
  readonly field: string;
  readonly message: string;
}

export type HttpMethod = 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE';

export interface RequestOptions {
  readonly method?: HttpMethod;
  readonly body?: unknown;
  readonly headers?: Readonly<Record<string, string>>;
  readonly signal?: AbortSignal;
  readonly timeoutSeconds?: number;
}

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly traceId?: string;
  readonly details: readonly ApiErrorDetail[];

  constructor(
    message: string,
    status: number,
    code: string,
    traceId?: string,
    details: readonly ApiErrorDetail[] = [],
  ) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
    this.traceId = traceId;
    this.details = details;
  }
}

const TRACEPARENT_PATTERN = /^[0-9a-f]{2}-([0-9a-f]{32})-[0-9a-f]{16}-[0-9a-f]{2}(?:$|-)/;
const ZERO_TRACE_ID = '0'.repeat(32);

function extractTraceIdFromHeaders(headers: Headers): string | undefined {
  const header = headers.get('traceparent')?.trim();
  if (!header) return undefined;
  const match = TRACEPARENT_PATTERN.exec(header);
  const traceId = match?.[1];
  return traceId && traceId !== ZERO_TRACE_ID ? traceId : undefined;
}

function parseErrorDetails(value: unknown): readonly ApiErrorDetail[] {
  if (!Array.isArray(value)) return [];
  const details: ApiErrorDetail[] = [];
  for (const entry of value) {
    if (
      typeof entry === 'object' &&
      entry !== null &&
      typeof (entry as Record<string, unknown>).field === 'string' &&
      typeof (entry as Record<string, unknown>).message === 'string'
    ) {
      details.push({
        field: (entry as Record<string, string>).field as string,
        message: (entry as Record<string, string>).message as string,
      });
    }
  }
  return details;
}

function toApiError(response: Response, body: unknown): ApiError {
  const record = typeof body === 'object' && body !== null ? (body as Record<string, unknown>) : {};
  const message =
    typeof record.message === 'string' ? record.message : `请求失败（HTTP ${response.status}）`;
  const code = typeof record.code === 'string' ? record.code : 'HTTP_ERROR';
  const traceId =
    typeof record.trace_id === 'string'
      ? record.trace_id
      : extractTraceIdFromHeaders(response.headers);
  const details = parseErrorDetails(record.details);
  return new ApiError(message, response.status, code, traceId, details);
}

async function performRequest(
  path: string,
  options: RequestOptions,
  expectJson: boolean,
): Promise<unknown> {
  const { method = 'GET', body, headers: extraHeaders, signal, timeoutSeconds } = options;
  if (timeoutSeconds !== undefined && (!Number.isFinite(timeoutSeconds) || timeoutSeconds <= 0)) {
    throw new RangeError('timeoutSeconds 必须是大于 0 的有限数值');
  }
  if (signal?.aborted) throw signal.reason;

  const controller = new AbortController();
  const cancel = () => controller.abort(signal?.reason);
  signal?.addEventListener('abort', cancel, { once: true });
  const timeoutMs = (timeoutSeconds ?? clientConfig.request_timeout_seconds) * 1000;
  const timeout = setTimeout(() => controller.abort(), timeoutMs);

  const headers = new Headers({ Accept: 'application/json' });
  if (extraHeaders) {
    for (const [key, value] of Object.entries(extraHeaders)) {
      headers.set(key, value);
    }
  }

  let serializedBody: string | undefined;
  if (body !== undefined) {
    if (!headers.has('Content-Type')) {
      headers.set('Content-Type', 'application/json');
    }
    serializedBody = JSON.stringify(body);
  }

  try {
    const response = await fetch(path, {
      method,
      headers,
      body: serializedBody,
      signal: controller.signal,
    });
    if (!response.ok) {
      const errorBody = await response.json().catch(() => null);
      throw toApiError(response, errorBody);
    }
    if (!expectJson) {
      return undefined;
    }
    const rawText = await response.text();
    if (!rawText.trim()) {
      throw new ApiError(
        '接口未返回有效 JSON',
        response.status,
        'INVALID_JSON',
        extractTraceIdFromHeaders(response.headers),
      );
    }
    try {
      return JSON.parse(rawText) as unknown;
    } catch {
      throw new ApiError(
        '接口未返回有效 JSON',
        response.status,
        'INVALID_JSON',
        extractTraceIdFromHeaders(response.headers),
      );
    }
  } catch (error) {
    if (signal?.aborted) throw error;
    if (error instanceof ApiError) throw error;
    throw new ApiError(
      controller.signal.aborted ? '请求超时，请稍后重试' : '无法连接后端，请确认服务已启动',
      0,
      controller.signal.aborted ? 'TIMEOUT' : 'NETWORK_ERROR',
    );
  } finally {
    clearTimeout(timeout);
    signal?.removeEventListener('abort', cancel);
  }
}

type JsonRequestPath<T> = [T] extends [void] ? never : string;

/** 发起要求返回有效 JSON 响应体的请求；204 No Content 或无响应体操作请使用 requestVoid。 */
export function requestJSON<T>(path: JsonRequestPath<T>, options: RequestOptions = {}): Promise<T> {
  return performRequest(path, options, true) as Promise<T>;
}

/** 发起允许空响应体（如 204 No Content）的请求，仍支持 JSON body 序列化与统一错误解析。 */
export async function requestVoid(path: string, options: RequestOptions = {}): Promise<void> {
  await performRequest(path, options, false);
}

export function getJSON<T>(path: JsonRequestPath<T>, signal?: AbortSignal): Promise<T> {
  return requestJSON<T>(path, { method: 'GET', signal });
}

/** 发起返回 JSON 响应体的写请求；无响应体（如 204）的写操作请使用 requestVoid。 */
export function sendJSON<TResponse, TBody = unknown>(
  path: JsonRequestPath<TResponse>,
  method: Exclude<HttpMethod, 'GET'>,
  body?: TBody,
  options: Omit<RequestOptions, 'method' | 'body'> = {},
): Promise<TResponse> {
  return requestJSON<TResponse>(path, { ...options, method, body });
}

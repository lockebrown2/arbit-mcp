export declare const VERSION: string;

export interface TaskOptions {
  /** The most steps the agent may take, 1 to 100. */
  max_steps?: number;
  browser?: "auto" | "standard" | "stealth" | "desktop";
  /** A JSON Schema for the answer; the parsed answer is in task.output. */
  output_schema?: Record<string, unknown>;
  /** Run a saved recipe. The task can be left out. */
  recipe_id?: string;
  deterministic_only?: boolean | "hybrid";
  workflow_id?: string;
  params?: Record<string, string | number>;
  keep_session?: boolean;
  session_id?: string;
  webhook_url?: string;
  webhook_secret?: string;
  /** Up to 5 files; data is base64. */
  files?: { name: string; data: string }[];
  /** Your own retry key. By default each start gets a new one. */
  idempotencyKey?: string;
  /** Any other field of the API, sent as given. */
  [field: string]: unknown;
}

export interface WaitOptions {
  /** Stop waiting after this long (the task keeps running). */
  timeoutMs?: number;
}

export declare class Task<T = any> {
  id: string;
  status: "queued" | "running" | "completed" | "error" | "stopped";
  /** The answer as text. */
  result?: string | null;
  /** The answer as JSON, with output_schema. */
  output?: T | null;
  /** Why output is null. */
  output_error?: string | null;
  /** Whether the agent says it did the task. */
  success?: boolean | null;
  error?: string | null;
  steps?: number | null;
  credits_used?: number | null;
  /** Files the agent made. */
  outputs?: { name: string; size: number }[];
  session_id?: string | null;
  recipe_id?: string | null;
  deviation?: Record<string, unknown> | null;
  [field: string]: any;
  /** The answer. */
  toString(): string;
}

export declare class Arbit {
  constructor(options?: { apiKey?: string; baseUrl?: string });
  run<T = any>(task: string, options?: TaskOptions & WaitOptions): Promise<Task<T>>;
  run<T = any>(options: TaskOptions & WaitOptions): Promise<Task<T>>;
  start<T = any>(task: string, options?: TaskOptions): Promise<Task<T>>;
  start<T = any>(options: TaskOptions): Promise<Task<T>>;
  get<T = any>(taskId: string): Promise<Task<T>>;
  wait<T = any>(taskId: string, options?: WaitOptions): Promise<Task<T>>;
  stop(taskId: string): Promise<void>;
  download(taskId: string, name: string): Promise<Uint8Array>;
  credits(): Promise<number>;
}

export declare class ArbitError extends Error {
  /** The HTTP status; undefined if the server was not reached. */
  status?: number;
  code?: string;
  detail?: any;
}
export declare class OutOfCredits extends ArbitError { get buyUrl(): string; }
export declare class TaskFailed extends ArbitError { task: Task; }
export declare class WaitTimeout extends ArbitError { taskId: string; }

export declare function verifyWebhook(body: string | Uint8Array, signature: string | null | undefined, secret: string): boolean;

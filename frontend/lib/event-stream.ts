export interface StreamEvent {
  name: string;
  /** The text of the `data:` line. The caller parses and validates it. */
  data: string;
}

/**
 * Turns the bytes of an event stream into events. The network can cut the bytes anywhere, even inside a
 * character, so text is kept until its line is complete and an event until its blank line. An event that
 * is still incomplete when the stream closes is dropped.
 */
export async function* readEventStream(body: ReadableStream<Uint8Array>): AsyncGenerator<StreamEvent> {
  const reader = body.getReader();
  const decoder = new TextDecoder();
  let unfinishedLine = '';
  let name: string | null = null;
  let data: string | null = null;

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) return;

      const lines = (unfinishedLine + decoder.decode(value, { stream: true })).split('\n');
      unfinishedLine = lines.pop() ?? '';

      for (const line of lines) {
        if (line.startsWith('event:')) {
          name = line.slice('event:'.length).trim();
        } else if (line.startsWith('data:')) {
          data = line.slice('data:'.length).trim();
        } else if (line === '') {
          if (name !== null && data !== null) yield { name, data };
          name = null;
          data = null;
        }
      }
    }
  } finally {
    // Closes the connection when the caller stops early. On a broken connection this rejects, which must
    // not replace what the caller already received.
    reader.cancel().catch(() => undefined);
  }
}

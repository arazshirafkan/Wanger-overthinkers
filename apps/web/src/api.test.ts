import { afterEach, expect, test, vi } from 'vitest'
import { ApiError, api, session, streamReply } from './api.ts'

afterEach(() => vi.unstubAllGlobals())

const respond = (response: Response) =>
  vi.stubGlobal(
    'fetch',
    vi.fn<typeof fetch>(async () => response),
  )

test('events are read correctly wherever the network splits them', async () => {
  const bytes = new TextEncoder().encode(
    'event: delta\ndata: {"text":"سلام"}\n\nevent: saved\ndata: {"id":"1"}\n\n',
  )
  const body = new ReadableStream({
    start(controller) {
      // One byte at a time, so even Persian letters are cut in half.
      for (const byte of bytes) controller.enqueue(new Uint8Array([byte]))
      controller.close()
    },
  })
  respond(new Response(body))
  const events = []
  for await (const event of streamReply('/x')) events.push(event)
  expect(events).toEqual([
    { event: 'delta', data: { text: 'سلام' } },
    { event: 'saved', data: { id: '1' } },
  ])
})

test('an ended session is reported, a wrong password is not', async () => {
  session.onEnded = vi.fn<() => void>()
  respond(new Response(null, { status: 401 }))
  await expect(api('POST', '/auth/sign-in')).rejects.toEqual(new ApiError(401))
  expect(session.onEnded).not.toHaveBeenCalled()
  await expect(api('GET', '/memories')).rejects.toThrow('401')
  expect(session.onEnded).toHaveBeenCalledOnce()
})

import { expect, test } from 'vitest'
import { client } from './api/client.gen'

test('calls the API under /api, the prefix Caddy and Vite forward to the backend', () => {
  expect(client.getConfig().baseUrl).toBe('/api')
})

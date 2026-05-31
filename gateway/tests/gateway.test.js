const axios = require('axios')
const { spawn } = require('child_process')

// Helper to start the gateway server
function startGateway() {
  return new Promise((resolve, reject) => {
    const proc = spawn('node', ['src/index.js'], { cwd: __dirname + '/../', env: process.env })
    proc.stdout.on('data', (data) => {
      if (data.toString().includes('Axon Gateway running')) {
        resolve(proc)
      }
    })
    proc.stderr.on('data', (data) => console.error('gateway err', data.toString()))
    setTimeout(() => reject(new Error('Gateway failed to start')), 5000)
  })
}

describe('Axon Gateway integration', () => {
  let serverProcess

  beforeAll(async () => {
    serverProcess = await startGateway()
    // Give it a moment to be ready
    await new Promise(r => setTimeout(r, 1000))
  })

  afterAll(() => {
    serverProcess.kill()
  })

  test('Cache miss leads to provider call (mocked)', async () => {
    // We'll mock the router endpoints using nock
    const nock = require('nock')
    const router = nock('http://localhost:8000')
    router.post('/cache-lookup').reply(200, { cached: false })
    router.post('/select-model').reply(200, { selected_model: 'gpt-4o', fallback_models: [] })
    router.post('/score-response').reply(200, { score: 95, meets_threshold: true })
    router.post('/cache-store').reply(200, { stored: true })

    const resp = await axios.post('http://localhost:3000/v1/completions', {
      prompt: 'Hello world',
      temperature: 0.7,
      model: 'gpt-4o'
    })
    expect(resp.status).toBe(200)
    expect(resp.data).toBeDefined()
  })

  test('Cache hit returns cached response', async () => {
    const nock = require('nock')
    const router = nock('http://localhost:8000')
    const cachedResponse = { answer: 'cached result' }
    router.post('/cache-lookup').reply(200, { cached: true, response: cachedResponse })

    const resp = await axios.post('http://localhost:3000/v1/completions', {
      prompt: 'Same prompt',
      temperature: 0.7
    })
    expect(resp.data).toEqual(cachedResponse)
  })
})

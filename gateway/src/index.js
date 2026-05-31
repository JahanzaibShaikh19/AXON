const { createServer } = require('fastify')
const { OpenAI } = require('@anthropic-ai/sdk')
const { redis } = require('./redis')

// Initialize Redis connection
await redis.connect()

const server = createServer({ http: { proxy: true } })
// Feature attribution middleware – reads x-axon-feature header and logs it
const { pool } = require('./db')

// Ensure request_logs table exists
async function ensureRequestLogsTable() {
  const client = await pool.connect()
  try {
    await client.query(`
      CREATE TABLE IF NOT EXISTS request_logs (
        id SERIAL PRIMARY KEY,
        ts TIMESTAMPTZ DEFAULT NOW(),
        feature TEXT,
        tokens INTEGER,
        cost NUMERIC
      );
    `)
  } finally {
    client.release()
  }
}

ensureRequestLogsTable().catch(err => console.error('Failed to ensure request_logs table', err))
const piiSentinel = require('./pii-sentinel')
server.register(piiSentinel)
server.register(require('./shadow-mode'))
// Initialize OpenAI client with AXON key
const axonClient = new OpenAI({
  apiKey: process.env.AXON_KEY,
  baseURL: 'https://gateway.axon.ai/v1'
})

// Health check endpoint
server.get('/health', (request, reply) => {
  reply.send({ status: 'healthy' })
})

// Feature cost aggregation endpoint

// Cache metrics endpoint
server.get('/metrics/cache', async (request, reply) => {
  const client = await pool.connect()
  try {
    const totalRes = await client.query('SELECT COUNT(*) FROM request_logs')
    const hitsRes = await client.query('SELECT COUNT(*) FROM request_logs WHERE cost > 0')
    reply.send({
      total_requests: parseInt(totalRes.rows[0].count, 10),
      cache_hits: parseInt(hitsRes.rows[0].count, 10),
      hit_rate: totalRes.rows[0].count
        ? (parseInt(hitsRes.rows[0].count, 10) / parseInt(totalRes.rows[0].count, 10)) * 100
        : 0,
    })
  } catch (err) {
    server.log.error('Cache metric error', err)
    reply.code(500).send({ error: 'Metric query failed' })
  } finally {
    client.release()
  }
})
// Cache metrics endpoint
server.get('/metrics/feature-cost', async (request, reply) => {
  const client = await pool.connect()
  try {
    const res = await client.query(`
      SELECT feature, SUM(tokens) AS total_tokens, SUM(cost) AS total_cost
      FROM request_logs
      GROUP BY feature
    `)
    reply.send(res.rows)
  } catch (err) {
    server.log.error('Feature cost metric error', err)
    reply.code(500).send({ error: 'Metric query failed' })
  } finally {
    client.release()
  }
})

// Example API route (to be replaced with full implementation)
// Cache metrics endpoint
// Stripe usage route registration
const { handleUsageRecord } = require('./stripe')
server.post('/billing/usage', async (req, reply) => {
  await handleUsageRecord(req, reply)
})
const axios = require('axios')

// Helper to call router services
async function callRouter(endpoint, payload) {
  const url = `http://localhost:8000${endpoint}`
  const resp = await axios.post(url, payload)
  return resp.data
}

server.post('/v1/completions', async (request, reply) => {
  const { model, prompt, temperature, messages } = request.body

  // 1. PII sentinel already ran in preHandler, masked prompt is in request.body
  // 2. Check semantic cache
  const cacheResult = await callRouter('/cache-lookup', { prompt })
  if (cacheResult.cached) {
    // Restore PII will be handled by pii-sentinel onSend hook
    return reply.send(cacheResult.response)
  }

  // 3. Model selection
  const selection = await callRouter('/select-model', { prompt, models: model ? [model] : undefined })
  let selectedModel = selection.selected_model
  const fallbackModels = selection.fallback_models

  // 4. Provider call (placeholder – using Axon client directly)
  async function invokeProvider(mdl) {
    return await axonClient.completions.create({ model: mdl, prompt, temperature })
  }

  let providerResponse = await invokeProvider(selectedModel)

  // 5. Quality scoring
  const scoreResult = await callRouter('/score-response', {
    prompt,
    response: providerResponse?.choices?.[0]?.text || providerResponse?.choices?.[0]?.message?.content,
    model_used: selectedModel,
    user_feedback: null
  })

  // 6. Fallback if needed
  let idx = 0
  while (!scoreResult.meets_threshold && idx < fallbackModels.length) {
    selectedModel = fallbackModels[idx]
    providerResponse = await invokeProvider(selectedModel)
    const newScore = await callRouter('/score-response', {
      prompt,
      response: providerResponse?.choices?.[0]?.text || providerResponse?.choices?.[0]?.message?.content,
      model_used: selectedModel,
      user_feedback: null
    })
    Object.assign(scoreResult, newScore)
    idx++
  }

  // 7. Store in cache if we have a good response
  if (scoreResult.meets_threshold) {
    await callRouter('/cache-store', { prompt, response: providerResponse })
  }

  // Log usage (tokens) and feature tag after sending response
    const tokensUsed = providerResponse?.usage?.total_tokens || 0
    const featureTag = request.headers['x-axon-feature'] || null
    const costPerToken = 0.001 / 1000 // $0.001 per 1k tokens (example rate)
    const cost = tokensUsed * costPerToken
    // Persist usage to DB
    try {
      const client = await pool.connect()
      await client.query(
        `INSERT INTO request_logs (feature, tokens, cost) VALUES ($1, $2, $3)`,
        [featureTag, tokensUsed, cost]
      )
      client.release()
    } catch (dbErr) {
      server.log.error('Failed to store usage log', dbErr)
    }
    // Also send to router for any downstream accounting (optional)
    try {
      await axios.post('http://localhost:8000/log-usage', { tokens: tokensUsed, feature: featureTag })
    } catch (e) {
      server.log.error('Failed to log usage to router', e)
    }
    reply.send(providerResponse)
})
// Start server
const start = async () => {
  try {
    await server.listen(3000, '0.0.0.0')
    console.log('Axon Gateway running on http://0.0.0.0:3000')
  } catch (error) {
    console.error('Failed to start server:', error)
    process.exit(1)
  }
}

start()
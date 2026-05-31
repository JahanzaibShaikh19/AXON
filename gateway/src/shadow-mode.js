const fp = require('fastify-plugin')
const axios = require('axios')

/**
 * Shadow Mode Fastify plugin
 * -------------------------------------------------
 * For every incoming request the plugin asynchronously clones the request
 * payload and forwards it to the router's `/shadow` endpoint. The shadow
 * call runs the full model‑selection, caching and quality‑scoring pipeline
 * but its result is never sent back to the client – it is only logged for
 * analysis.
 *
 * The plugin is deliberately fire‑and‑forget: it does not block the main
 * request/response cycle. Errors are caught and logged so they never affect
 * the live response.
 */
module.exports = fp(async (fastify, opts) => {
  // Attach a hook that runs after the main reply has been sent
  fastify.addHook('onResponse', async (request, reply) => {
    try {
      // Clone only the JSON body (ignore files, streams, etc.)
      const payload = request.body || {}
      // Forward to the router shadow endpoint (running on localhost:8000)
      await axios.post('http://localhost:8000/shadow', payload, {
        timeout: 5000, // we don't need to wait long; just fire‑and‑forget
      })
    } catch (err) {
      // Log but never interrupt the normal flow
      fastify.log.error({ err }, 'Shadow mode request failed')
    }
  })
}, { name: 'shadow-mode' })
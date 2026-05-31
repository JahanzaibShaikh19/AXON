const Stripe = require('stripe')
const stripe = Stripe(process.env.STRIPE_SECRET_KEY)

/**
 * Stripe usage record endpoint – expects JSON:
 * { tokens: number, feature?: string }
 * The amount is calculated using a simple cost per token (e.g., $0.001 per 1k tokens).
 */
async function handleUsageRecord(req, reply) {
  const { tokens, feature } = req.body
  if (typeof tokens !== 'number' || tokens <= 0) {
    reply.code(400).send({ error: 'Invalid token count' })
    return
  }
  // Convert tokens to usage unit (rounded to nearest integer)
  const usageQuantity = Math.ceil(tokens / 1000) // 1 unit = 1k tokens
  try {
    const usageRecord = await stripe.subscriptionItems.createUsageRecord(
      process.env.STRIPE_SUBSCRIPTION_ITEM, // Subscription item ID set in env
      {
        quantity: usageQuantity,
        timestamp: Math.floor(Date.now() / 1000),
        action: 'increment',
        // Optionally attach metadata for feature attribution
        ...(feature && { metadata: { feature } })
      }
    )
    reply.send({ success: true, usageRecord })
  } catch (err) {
    console.error('Stripe usage record error', err)
    reply.code(500).send({ error: 'Stripe error' })
  }
}

module.exports = { handleUsageRecord }
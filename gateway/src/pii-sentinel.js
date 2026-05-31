const fp = require('fastify-plugin')

module.exports = fp(async (fastify, options) => {
  const PII_PATTERNS = {
    EMAIL: /\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b/g,
    PHONE: /\b\(?(\d{3})\)?[-.\s]?(\d{3})[-.\s]?(\d{4})\b/g,
    SSN: /\b(?!000|666|9\d{2})\d{3}[-\s]?(?!00)\d{2}[-\s]?(?!0000)\d{4}\b/g,
    CREDIT_CARD: /\b(?:\d{4}[-\s]?){3}\d{4}\b/g,
    DATE: /\b\d{1,2}[-/]\d{1,2}[-/]\d{2,4}\b/g,
    SSN_SIMPLE: /\b\d{3}-\d{2}-\d{4}\b/g
  }

  function maskPII(text, replacements = {}) {
    let maskedText = text

    Object.entries(PII_PATTERNS).forEach(([type, pattern]) => {
      matches = maskedText.match(pattern)
      if (matches) {
        matches.forEach(match => {
          const replacement = replacements[match] || `[${type}_${replacements.length || Object.keys(replacements).length + 1}]`
          maskedText = maskedText.replace(match, replacement)
          replacements[match] = replacement
        })
      }
    })

    return { maskedText, replacements }
  }

  function restorePII(response, replacements) {
    let restoredText = response
    Object.entries(replacements).forEach(([original, masked]) => {
      restoredText = restoredText.replace(masked, original)
    })
    return restoredText
  }

  fastify.addHook('preHandler', async (request, reply) => {
    if (request.body && request.body.messages) {
      const allReplacements = {}

      request.body.messages.forEach(message => {
        if (message.content) {
          const { maskedText, replacements } = maskPII(message.content, allReplacements)
          message.content = maskedText
        }
      })

      request.piiReplacements = allReplacements
      request.headers['x-axon-pii-masked'] = 'true'
    }
  })

  fastify.addHook('onSend', async (request, reply, payload) => {
    if (request.piiReplacements && payload) {
      try {
        const response = JSON.parse(payload)
        if (response.choices && response.choices[0]) {
          const choice = response.choices[0]
          if (choice.message && choice.message.content) {
            choice.message.content = restorePII(choice.message.content, request.piiReplacements)
          }
        }
        return JSON.stringify(response)
      } catch (e) {
        console.error('PII restoration failed:', e)
      }
    }
    return payload
  })

  fastify.decorate('pii', {
    maskPII,
    restorePII,
    detectPII: (text) => {
      const detected = []
      Object.entries(PII_PATTERNS).forEach(([type, pattern]) => {
        const matches = text.match(pattern)
        if (matches) {
          detected.push({ type, values: matches })
        }
      })
      return detected
    }
  })
})
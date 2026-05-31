const { createClient } = require('ioredis')

const redis = createClient({
  url: process.env.REDIS_URL || 'redis://localhost:6379'
})

module.exports = { redis }
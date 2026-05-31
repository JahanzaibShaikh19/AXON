const { Pool } = require('pg')

// Connection pool – reads DB_URL from environment (same as router)
const pool = new Pool({
  connectionString: process.env.DB_URL,
  // optionally set max connections, idle timeout etc.
})

module.exports = { pool }
import type { NextConfig } from 'next'

// Backend service reachable from the Next.js server (Compose network by default).
const backendInternalUrl = process.env.BACKEND_INTERNAL_URL

const nextConfig: NextConfig = {
  reactStrictMode: true,
  // The architecture explorer signs staff in and out and reads its data through the same origin; the
  // backend alone decides access from the bearer token (ADR 0014). The login and logout sources have
  // no trailing slash because Next.js redirects slashed paths before rewriting them.
  async rewrites() {
    return [
      { source: '/api/v1/accounts/auth/login', destination: `${backendInternalUrl}/api/v1/accounts/auth/login/` },
      { source: '/api/v1/accounts/auth/logout', destination: `${backendInternalUrl}/api/v1/accounts/auth/logout/` },
      { source: '/docs-diagram/data.json', destination: `${backendInternalUrl}/docs-diagram/data.json` },
      { source: '/docs-diagram/metadata', destination: `${backendInternalUrl}/docs-diagram/metadata` }
    ]
  }
}

export default nextConfig

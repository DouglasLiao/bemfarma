import type { NextConfig } from 'next'

// Django service reachable from the Next.js server (Compose network by default).
const DEFAULT_BACKEND_INTERNAL_URL = 'http://backend:8000'
const backendInternalUrl = process.env.BACKEND_INTERNAL_URL ?? DEFAULT_BACKEND_INTERNAL_URL

const nextConfig: NextConfig = {
  reactStrictMode: true,
  // The architecture explorer reads its data through the same origin, so the Django session cookie
  // reaches the backend, which alone decides access (ADR 0014).
  async rewrites() {
    return [
      { source: '/docs-diagram/data.json', destination: `${backendInternalUrl}/docs-diagram/data.json` },
      { source: '/docs-diagram/metadata', destination: `${backendInternalUrl}/docs-diagram/metadata` }
    ]
  }
}

export default nextConfig

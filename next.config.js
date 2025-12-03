/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  images: {
    domains: [],
  },
}

module.exports = {
  allowedDevOrigins: ['local-origin.dev', '*.local-origin.dev'],
}

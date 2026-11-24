import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Minimal build output for the Docker image.
  output: "standalone",
  experimental: {
    // Backend accepts files up to 5 MB; the default Server Action limit is 1 MB.
    serverActions: { bodySizeLimit: "6mb" },
  },
  cacheComponents: true,
  partialPrefetching: true,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;

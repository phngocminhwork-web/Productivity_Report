import type { NextConfig } from "next";

const backendUrl = process.env.BACKEND_URL || "http://127.0.0.1:8765";
const isStaticExport = process.env.NEXT_EXPORT === "1";

const turbopackConfig: NextConfig["turbopack"] = {
  rules: {
    "*.css": {
      loaders: ["@tailwindcss/turbopack"],
      as: "*.css",
    },
  },
};

const nextConfig: NextConfig = isStaticExport
  ? {
      output: "export",
      images: { unoptimized: true },
      turbopack: turbopackConfig,
    }
  : {
      turbopack: turbopackConfig,
      async rewrites() {
        return [
          {
            source: "/api/:path*",
            destination: `${backendUrl}/api/:path*`,
          },
          {
            source: "/bao_cao_ca.csv",
            destination: `${backendUrl}/bao_cao_ca.csv`,
          },
        ];
      },
    };

export default nextConfig;

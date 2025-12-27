/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  typescript: {
    ignoreBuildErrors: false,
  },
  eslint: {
    ignoreDuringBuilds: false,
  },
  webpack: (config, { isServer }) => {
    if (isServer) {
      // Use function form for more control over externals
      const originalExternals = config.externals || [];

      config.externals = [
        ...(Array.isArray(originalExternals) ? originalExternals : [originalExternals]),
        (context, request, callback) => {
          // Exclude PDF-related packages from server bundle
          if (
            request === 'canvas' ||
            request.startsWith('react-pdf') ||
            request.startsWith('pdfjs-dist') ||
            request.includes('pdf.worker')
          ) {
            return callback(null, `commonjs ${request}`);
          }
          callback();
        },
      ];
    }

    // Handle problematic modules for both client and server
    config.resolve = config.resolve || {};
    config.resolve.alias = {
      ...config.resolve.alias,
      canvas: false,
      encoding: false,
    };

    // Ignore warnings
    config.ignoreWarnings = [
      { module: /node_modules\/canvas/ },
      { module: /node_modules\/encoding/ },
    ];

    return config;
  },
};

export default nextConfig;

export default function config(phase) {
  const dev = phase === "phase-development-server";
  return {
    output: dev ? undefined : "export",
    devIndicators: false,
    images: { unoptimized: true },
    ...(dev
      ? {
          async rewrites() {
            return [
              {
                source: "/api/:path*",
                destination: "http://127.0.0.1:8000/api/:path*",
              },
            ];
          },
        }
      : {}),
  };
}

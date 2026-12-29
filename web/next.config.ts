import type { NextConfig } from "next";

const basePath = process.env.NEXT_PUBLIC_BASE_PATH ?? "";

// Static export: the site is plain files, so it can be hosted for free anywhere.
const config: NextConfig = { output: "export", basePath, trailingSlash: true, images: { unoptimized: true } };
export default config;

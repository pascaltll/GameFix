import deckyPlugin from "@decky/rollup";

export default deckyPlugin({}, process.env.GAMEFIX_MANIFEST_DIR || ".");

// loader_hooks.mjs - lets Node import the browser files.
// The browser files import "/dom.js" (an absolute path on the web server).
// This hook maps such paths to real files in the static folder (env STATIC_DIR).
import { pathToFileURL } from "node:url";
import path from "node:path";

const STATIC_DIR = process.env.STATIC_DIR;

export async function resolve(specifier, context, nextResolve) {
  if (specifier.startsWith("/") && STATIC_DIR && !specifier.startsWith(STATIC_DIR)) {
    return {
      url: pathToFileURL(path.join(STATIC_DIR, specifier)).href,
      shortCircuit: true,
    };
  }
  return nextResolve(specifier, context);
}

// The static folder has no package.json, so say clearly that .js files there are ES modules.
export async function load(url, context, nextLoad) {
  // A "?x=1" ending (used to load app.js again for each theme) is ignored here.
  const plain = url.split("?")[0];
  if (STATIC_DIR && plain.startsWith(pathToFileURL(STATIC_DIR).href) && plain.endsWith(".js")) {
    return nextLoad(url, { ...context, format: "module" });
  }
  return nextLoad(url, context);
}

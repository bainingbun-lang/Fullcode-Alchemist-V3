const fs = require("node:fs");

fs.mkdirSync("dist", { recursive: true });
fs.copyFileSync("index.js", "dist/index.js");
fs.copyFileSync("sum.js", "dist/sum.js");

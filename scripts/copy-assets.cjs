const fs = require('node:fs');
const path = require('node:path');
const output = path.join(__dirname, '..', 'static', 'dist');
const modules = path.join(__dirname, '..', 'node_modules');
fs.mkdirSync(output, { recursive: true });
for (const [source, target] of [
  ['toastify-js/src/toastify.js', 'toastify.js'],
  ['toastify-js/src/toastify.css', 'toastify.css'],
  ['lucide/dist/umd/lucide.min.js', 'lucide.js'],
  ['@fontsource/vazirmatn/400.css', 'vazirmatn-400.css'],
  ['@fontsource/vazirmatn/600.css', 'vazirmatn-600.css'],
  ['@fontsource/vazirmatn/700.css', 'vazirmatn-700.css'],
]) {
  fs.copyFileSync(path.join(modules, source), path.join(output, target));
}
fs.cpSync(path.join(modules, '@fontsource/vazirmatn/files'), path.join(output, 'files'), { recursive: true });

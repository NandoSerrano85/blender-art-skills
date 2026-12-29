// Run the Khronos glTF validator on the files named, and print one line of JSON for each:
//   {"file": ..., "errors": n, "warnings": n, "messages": ["CODE at /pointer: text", ...]}
//
//   npm install --no-save --prefix tests gltf-validator@2.0.0-dev.3.10
//   node tests/validate_gltf.js file.glb other.gltf
//
// The validator checks a file against the glTF 2.0 specification. It says nothing about how the file looks.
const fs = require('fs');
const path = require('path');
const validator = require('gltf-validator');

(async () => {
  for (const file of process.argv.slice(2)) {
    const dir = path.dirname(file);
    try {
      const report = await validator.validateBytes(new Uint8Array(fs.readFileSync(file)), {
        uri: path.basename(file),
        externalResourceFunction: (uri) => fs.promises.readFile(path.join(dir, decodeURIComponent(uri))).then((b) => new Uint8Array(b)),
      });
      const bad = report.issues.messages.filter((m) => m.severity <= 1);
      console.log(JSON.stringify({file, errors: report.issues.numErrors, warnings: report.issues.numWarnings,
        messages: bad.map((m) => `${m.code} at ${m.pointer || '-'}: ${m.message}`)}));
    } catch (e) {
      console.log(JSON.stringify({file, errors: 1, warnings: 0, messages: [`could not be read: ${e}`]}));
    }
  }
})();

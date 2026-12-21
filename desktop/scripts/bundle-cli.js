// Run the CLI bundling script for this platform: PowerShell on Windows, POSIX sh elsewhere.
const { spawnSync } = require("node:child_process");
const path = require("node:path");

const windows = process.platform === "win32";
const script = path.join(__dirname, windows ? "bundle-cli.ps1" : "bundle-cli.sh");
const [command, args] = windows
  ? [process.env.FREEHAND_POWERSHELL || "powershell.exe",
     ["-NoProfile", "-ExecutionPolicy", "Bypass", "-File", script]]
  : ["sh", [script]];
const result = spawnSync(command, args, { stdio: "inherit" });
if (result.error) throw result.error;
process.exitCode = result.status === null ? 1 : result.status;

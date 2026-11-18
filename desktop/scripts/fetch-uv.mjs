// Download the pinned uv binary for a Rust target triple into src-tauri/binaries/,
// named the way Tauri expects for sidecars (uv-<triple>[.exe]).
// Usage: node scripts/fetch-uv.mjs [target-triple]   (defaults to the host's triple)
import { execFileSync } from 'node:child_process'
import { createWriteStream, existsSync, mkdirSync, mkdtempSync, copyFileSync, chmodSync, readdirSync, statSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { pipeline } from 'node:stream/promises'
import { Readable } from 'node:stream'

const UV_VERSION = '0.12.23'

function hostTriple() {
  const out = execFileSync('rustc', ['-vV'], { encoding: 'utf8' })
  return out.match(/^host: (.+)$/m)[1].trim()
}

const triple = process.argv[2] || hostTriple()
const windows = triple.includes('windows')
const asset = `uv-${triple}${windows ? '.zip' : '.tar.gz'}`
const url = `https://github.com/astral-sh/uv/releases/download/${UV_VERSION}/${asset}`
const binDir = new URL('../src-tauri/binaries/', import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1')
const dest = join(binDir, `uv-${triple}${windows ? '.exe' : ''}`)

if (existsSync(dest)) {
  console.log(`uv already present: ${dest}`)
  process.exit(0)
}
mkdirSync(binDir, { recursive: true })
const work = mkdtempSync(join(tmpdir(), 'uv-'))
const archive = join(work, asset)
console.log(`Downloading ${url}`)
const res = await fetch(url)
if (!res.ok) throw new Error(`download failed: ${res.status} ${url}`)
await pipeline(Readable.fromWeb(res.body), createWriteStream(archive))
execFileSync('tar', ['-xf', archive, '-C', work]) // bsdtar handles .zip on Windows too

function find(dir) {
  for (const name of readdirSync(dir)) {
    const p = join(dir, name)
    if (statSync(p).isDirectory()) {
      const hit = find(p)
      if (hit) return hit
    } else if (name === (windows ? 'uv.exe' : 'uv')) return p
  }
  return null
}
const bin = find(work)
if (!bin) throw new Error('uv binary not found in archive')
copyFileSync(bin, dest)
if (!windows) chmodSync(dest, 0o755)
console.log(`uv ${UV_VERSION} -> ${dest}`)

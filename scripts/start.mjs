import { existsSync, createReadStream, readFileSync, statSync } from 'node:fs'
import http from 'node:http'
import { extname, resolve, sep } from 'node:path'
import process from 'node:process'
import { fileURLToPath } from 'node:url'
import { spawnSync } from 'node:child_process'

const scriptDirectory = fileURLToPath(new URL('.', import.meta.url))
const packaged = existsSync(resolve(scriptDirectory, 'site-build/index.html'))
const project = packaged ? resolve(scriptDirectory, 'source') : resolve(scriptDirectory, '..')
const root = packaged ? resolve(scriptDirectory, 'site-build') : resolve(project, 'dist')
const port = Number(process.env.PORT ?? 8080)
if (!Number.isInteger(port) || port < 1 || port > 65535) throw new Error('PORT must be between 1 and 65535.')
function npm(args) {
  const result = spawnSync(process.platform === 'win32' ? 'npm.cmd' : 'npm', args, {
    cwd: project, stdio: 'inherit', shell: process.platform === 'win32',
  })
  if (result.status !== 0) process.exit(result.status ?? 1)
}
if (!packaged && !existsSync(resolve(root, 'index.html'))) {
  if (!existsSync(resolve(project, 'node_modules/vite'))) npm(['ci'])
  npm(['run', 'build'])
}

const security = JSON.parse(readFileSync(resolve(project, 'deploy/security.json'), 'utf8'))
const types = {
  '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8', '.json': 'application/json', '.wasm': 'application/wasm',
  '.mp4': 'video/mp4', '.md': 'text/plain; charset=utf-8', '.txt': 'text/plain; charset=utf-8',
  '.svg': 'image/svg+xml', '.png': 'image/png', '.glb': 'model/gltf-binary',
}

function fail(response, status, message, headers = {}) {
  response.writeHead(status, { ...headers, 'Content-Type': 'text/plain; charset=utf-8' })
  response.end(message)
}

http.createServer((request, response) => {
  for (const [key, value] of Object.entries(security)) response.setHeader(key, value)
  if (!['GET', 'HEAD'].includes(request.method)) return fail(response, 405, 'Method not allowed.', { Allow: 'GET, HEAD' })
  let file, size
  try {
    const path = decodeURIComponent(new URL(request.url, 'http://localhost').pathname)
    if (path.includes('\\')) throw new Error('Invalid path')
    file = resolve(root, '.' + (path === '/' ? '/index.html' : path))
    if (!file.startsWith(root + sep)) throw new Error('Invalid path')
    const stat = statSync(file)
    if (!stat.isFile()) throw new Error('Invalid path')
    size = stat.size
  } catch {
    return fail(response, 404, 'File not found.')
  }

  const headers = { 'Content-Type': types[extname(file)] ?? 'application/octet-stream', 'Accept-Ranges': 'bytes' }
  const range = request.headers.range
  let start = 0
  let end = size - 1
  if (range) {
    const match = /^bytes=(\d*)-(\d*)$/.exec(range)
    if (!match || (!match[1] && !match[2])) return fail(response, 416, 'Invalid range.', { 'Content-Range': `bytes */${size}` })
    start = match[1] ? Number(match[1]) : Math.max(0, size - Number(match[2]))
    end = match[1] && match[2] ? Math.min(end, Number(match[2])) : end
    if (start > end) return fail(response, 416, 'Range unavailable.', { 'Content-Range': `bytes */${size}` })
    headers['Content-Range'] = `bytes ${start}-${end}/${size}`
  }
  headers['Content-Length'] = Math.max(0, end - start + 1)
  response.writeHead(range ? 206 : 200, headers)
  if (request.method === 'HEAD' || !size) return response.end()
  const body = createReadStream(file, { start, end })
  body.on('error', () => response.destroy())
  response.on('close', () => body.destroy())
  body.pipe(response)
}).listen(port, '127.0.0.1', () => process.stdout.write(`SignConnect at http://127.0.0.1:${port}\n`))

import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { existsSync } from 'node:fs'
import { mkdtemp, readFile, readdir, rm, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join, resolve } from 'node:path'
import { setTimeout as delay } from 'node:timers/promises'

const baseUrl = process.env.TIMETABLE_FRONTEND_URL || 'http://localhost:5173'
if (process.env.TIMETABLE_CHROME_NO_SANDBOX === '1') {
  assert(['localhost', '127.0.0.1'].includes(new URL(baseUrl).hostname))
}
const chrome = process.env.CHROME_PATH || [
  'C:/Program Files/Google/Chrome/Application/chrome.exe',
  'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
  '/usr/bin/google-chrome',
  '/usr/bin/chromium',
].find(existsSync)
assert(chrome, 'Set CHROME_PATH to a Chrome or Chromium executable.')

async function eventually(callback, message) {
  const deadline = Date.now() + 20_000
  while (Date.now() < deadline) {
    const result = await callback()
    if (result) return result
    await delay(100)
  }
  throw new Error(message)
}

const temp = await mkdtemp(join(tmpdir(), 'timetable-browser-'))
const browser = spawn(chrome, [
  '--headless', '--disable-gpu', '--no-first-run', '--disable-background-networking',
  '--remote-debugging-port=0',
  ...(process.env.TIMETABLE_CHROME_NO_SANDBOX === '1' ? ['--no-sandbox'] : []),
  `--user-data-dir=${join(temp, 'profile')}`, 'about:blank',
], { stdio: ['ignore', 'ignore', process.env.TIMETABLE_CHROME_DEBUG === '1' ? 'inherit' : 'ignore'], windowsHide: true })
const browserExit = new Promise((resolveExit) => browser.once('close', resolveExit))
let socket

try {
  const portFile = join(temp, 'profile', 'DevToolsActivePort')
  await eventually(() => existsSync(portFile), 'Chrome did not open a debugging port.')
  const [port] = (await readFile(portFile, 'utf8')).split('\n')
  const targets = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json()
  socket = new WebSocket(targets.find((target) => target.type === 'page').webSocketDebuggerUrl)
  await new Promise((opened, failed) => {
    socket.addEventListener('open', opened, { once: true })
    socket.addEventListener('error', failed, { once: true })
  })

  let nextId = 0
  const pending = new Map()
  socket.addEventListener('close', () => {
    for (const { failed } of pending.values()) failed(new Error('Chrome disconnected.'))
    pending.clear()
  })
  socket.addEventListener('message', ({ data }) => {
    const { id, result, error } = JSON.parse(data)
    if (!pending.has(id)) return
    const { done, failed } = pending.get(id)
    pending.delete(id)
    if (error) failed(new Error(error.message))
    else done(result)
  })
  function command(method, params = {}) {
    return new Promise((done, failed) => {
      const id = ++nextId
      const timeout = setTimeout(() => {
        pending.delete(id)
        failed(new Error(`Chrome did not respond to ${method}.`))
      }, 20_000)
      pending.set(id, {
        done: (result) => { clearTimeout(timeout); done(result) },
        failed: (error) => { clearTimeout(timeout); failed(error) },
      })
      socket.send(JSON.stringify({ id, method, params }))
    })
  }
  async function evaluate(expression) {
    const response = await command('Runtime.evaluate', { expression, returnByValue: true })
    assert(!response.exceptionDetails, response.result.description)
    return response.result.value
  }
  async function setFiles(files) {
    const { root } = await command('DOM.getDocument')
    const { nodeId } = await command('DOM.querySelector', { nodeId: root.nodeId, selector: '#csv-files' })
    await command('DOM.setFileInputFiles', { nodeId, files })
  }
  async function countMeetings(count) {
    await eventually(
      () => evaluate(`document.querySelectorAll('.meeting').length === ${count}`),
      `Expected ${count} meeting cards.`,
    )
  }
  async function capture(path) {
    if (!path) return
    const { data } = await command('Page.captureScreenshot', { format: 'png' })
    await writeFile(path, Buffer.from(data, 'base64'))
  }
  const demoDir = process.env.TIMETABLE_DEMO_DIR
  const demoFrame = (name) => capture(demoDir && join(demoDir, `${name}.png`))

  await command('Emulation.setDeviceMetricsOverride', {
    width: 1440, height: 1060, deviceScaleFactor: 1, mobile: false,
  })
  await command('Browser.setDownloadBehavior', { behavior: 'allow', downloadPath: temp })
  await command('Page.navigate', { url: baseUrl })
  await eventually(() => evaluate("Boolean(document.querySelector('#csv-files'))"), 'Upload form did not appear.')
  assert(await evaluate("document.querySelector('button').disabled"))
  await demoFrame('start')

  const directory = resolve('data', 'sample')
  const files = (await readdir(directory)).filter((file) => file.endsWith('.csv'))
    .map((file) => join(directory, file))
  await setFiles(files)
  await demoFrame('upload')
  await evaluate("document.querySelector('button').click()")
  await countMeetings(5)
  assert.match(await evaluate("document.querySelector('.metrics').innerText"), /OPTIMAL/)

  await capture(process.env.TIMETABLE_SCREENSHOT)
  await demoFrame('results')

  await evaluate(`(() => {
    const filter = document.querySelector('.filters select');
    filter.value = 'C01';
    filter.dispatchEvent(new Event('change', { bubbles: true }));
  })()`)
  await countMeetings(3)
  await demoFrame('filter')
  await evaluate("document.querySelector('a.secondary').click()")
  const downloaded = await eventually(
    async () => (await readdir(temp)).find((file) => file.endsWith('.csv')),
    'CSV download did not finish.',
  )
  assert.equal((await readFile(join(temp, downloaded), 'utf8')).trim().split('\n').length, 6)

  await command('Page.reload')
  await countMeetings(5)
  await demoFrame('saved')
  await setFiles([files[0]])
  await evaluate("document.querySelector('button').click()")
  await eventually(
    () => evaluate("Boolean(document.querySelector('[role=alert]')?.textContent.includes('Missing'))"),
    'Incomplete upload did not display an error.',
  )
  await demoFrame('error')
  console.log('Browser workflow passed: upload, optimize, filter, export, reload, and upload errors.')
} finally {
  socket?.close()
  browser.kill()
  await browserExit
  await rm(temp, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 })
}

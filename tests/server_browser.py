"""Production bundle and genuine OpenHands inference with Chromium media replay."""
import os
from pathlib import Path
import subprocess
import tempfile
from time import sleep
from urllib.request import urlopen

from playwright.sync_api import expect, sync_playwright

from browser_smoke import ROOT, SPEECH_DOUBLE

ORIGIN = 'http://127.0.0.1:4188'


def await_http(url, child):
    for _ in range(180):
        if child.poll() is not None:
            raise RuntimeError(f'Service exited before {url} was ready')
        try:
            with urlopen(url, timeout=.5):
                return
        except OSError:
            sleep(.15)
    raise RuntimeError(f'Timed out waiting for {url}')


def verify(browser):
    context = browser.new_context(viewport={'width': 360, 'height': 780}, permissions=['camera'])
    page = context.new_page()
    page.add_init_script(SPEECH_DOUBLE)
    page.add_init_script("""
      window.cameraTracks = [];
      const nativeCamera = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
      navigator.mediaDevices.getUserMedia = async options => {
        const camera = await nativeCamera(options);
        window.cameraTracks.push(...camera.getTracks());
        return camera;
      };
    """)
    errors, predict_requests = [], []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.on('request', lambda request: predict_requests.append(request) if '/predict' in request.url else None)
    page.goto(ORIGIN)
    page.get_by_label('Recognition processing').select_option('server')
    consent = page.get_by_role('checkbox', name='Allow the SignConnect server', exact=False)
    expect(consent).to_be_enabled(timeout=20_000)
    expect(consent).not_to_be_checked()
    assert page.evaluate('document.documentElement.scrollWidth === innerWidth')
    expect(page.get_by_role('button', name='Start camera')).to_be_disabled()
    assert not predict_requests
    assert page.request.post(ORIGIN + '/api/recognition/predict', data=b'x',
                             headers={'Content-Type': 'video/mp4'}).status == 403
    consent.check()
    invalid = page.request.post(ORIGIN + '/api/recognition/predict', data=b'broken', headers={
        'Content-Type': 'video/mp4', 'X-SignConnect': 'explicit-video-consent',
    })
    assert invalid.status == 422
    page.get_by_label('Language', exact=True).select_option('hi-IN')
    page.get_by_text('Send a saved video to the server').click()
    file_control = page.locator('input[type=file]')
    file_control.set_input_files(ROOT / 'public/signs/FISH.mp4')
    expect(page.locator('.result strong')).to_have_text('मछली', timeout=30_000)
    page.get_by_role('button', name='परिणाम सुनें').click()
    assert page.evaluate('window.lastUtterance') == 'मछली'
    page.get_by_label('Language', exact=True).select_option('te-IN')
    expect(page.locator('.result strong')).to_have_text('చేప')
    page.get_by_role('button', name='Add to conversation').click()
    expect(page.locator('.timeline')).to_contain_text('చేప')
    print('PASS consent, real saved-video FISH inference, localized output and speech adapter', flush=True)

    page.get_by_role('button', name='Start camera').click()
    expect(page.get_by_text('Camera ready.', exact=False)).to_be_visible(timeout=20_000)
    auto = page.get_by_role('checkbox', name='Send consecutive short camera clips', exact=False)
    with page.expect_response(lambda r: r.url.endswith('/api/recognition/predict'), timeout=45_000) as event:
        auto.check()
    payload = event.value.json()
    assert event.value.ok and 'prediction' in payload, payload
    # Report what the real model returned on this particular streamed replay.
    print('CAMERA_REPLAY', payload, flush=True)
    consent.uncheck()
    expect(page.get_by_role('button', name='Start camera')).to_be_disabled()
    assert page.evaluate("window.cameraTracks.length && window.cameraTracks.every(t => t.readyState === 'ended')")
    assert page.evaluate("document.querySelector('[aria-label^=Server]').srcObject === null")
    assert len(predict_requests) >= 2
    assert not errors, errors
    print('PASS genuine automatic camera request, response, and track cleanup on consent revocation', flush=True)
    context.close()


def main():
    with tempfile.TemporaryDirectory() as temp:
        fixture = Path(temp) / 'fish.y4m'
        subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-threads', '1', '-i',
                        str(ROOT / 'public/signs/FISH.mp4'), '-vf', 'scale=384:218,fps=24',
                        '-pix_fmt', 'yuv420p', str(fixture)], check=True)
        backend = subprocess.Popen([os.sys.executable, '-m', 'uvicorn', 'server.app:app',
                                    '--host', '127.0.0.1', '--port', '8740', '--no-access-log'], cwd=ROOT)
        frontend = subprocess.Popen(['node', 'node_modules/vite/bin/vite.js', 'preview',
                                     '--host', '127.0.0.1', '--port', '4188', '--outDir', 'dist-full',
                                     '--strictPort'], cwd=ROOT, env={**os.environ, 'SIGNCONNECT_DEV_PROXY': '1'})
        try:
            await_http('http://127.0.0.1:8740/api/recognition/status', backend)
            await_http(ORIGIN, frontend)
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(executable_path=os.environ.get('CHROMIUM_EXECUTABLE'),
                    args=['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream',
                          f'--use-file-for-fake-video-capture={fixture}'])
                try:
                    verify(browser)
                finally:
                    browser.close()
        finally:
            frontend.terminate()
            backend.terminate()
            frontend.wait(timeout=15)
            backend.wait(timeout=15)


if __name__ == '__main__':
    main()

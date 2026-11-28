"""Production-build browser checks. Camera input replays a real ISL recording."""
import argparse
from statistics import median
import os
import subprocess
import tempfile
from pathlib import Path
from urllib.request import urlopen

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
ORIGIN = 'http://127.0.0.1:4187'

SPEECH_DOUBLE = """
class TestSpeechRecognition {
  start() {
    window.recognitionLanguage = this.lang;
    this.onstart?.();
    setTimeout(() => {
      const transcripts = {'en-IN': 'thank you', 'hi-IN': 'धन्यवाद', 'te-IN': 'ధన్యవాదాలు'};
      this.onresult?.({ results: [[{ transcript: transcripts[this.lang] }]], resultIndex: 0 });
      this.onend?.();
    }, 80);
  }
  abort() { window.microphoneAbortCount = (window.microphoneAbortCount || 0) + 1; }
}
window.SpeechRecognition = TestSpeechRecognition;
window.speechSynthesis.getVoices = () => ['en-IN', 'hi-IN', 'te-IN'].map(lang => ({localService: true, lang}));
window.SpeechSynthesisUtterance = class { constructor(text) { this.text = text; } };
window.speechSynthesis.speak = utterance => {
  window.lastUtterance = utterance.text;
  (window.spokenParts ??= []).push([utterance.lang, utterance.text]);
};
"""


def web_checks(browser):
    context = browser.new_context(viewport={'width': 360, 'height': 780}, is_mobile=True, has_touch=True)
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.add_init_script(SPEECH_DOUBLE)
    page.add_init_script(path=ROOT / 'node_modules/axe-core/axe.min.js')
    response = page.goto(ORIGIN)
    assert "frame-ancestors 'none'" in response.headers['content-security-policy']
    assert response.headers['x-content-type-options'] == 'nosniff'
    expect(page.get_by_role('button', name='Start camera')).to_be_disabled()
    assert page.evaluate('document.documentElement.scrollWidth === innerWidth')
    audit = page.evaluate("async () => (await axe.run({runOnly: ['wcag2a', 'wcag2aa', 'wcag21aa']})).violations")
    assert not audit, [(item['id'], [node['target'] for node in item['nodes']]) for item in audit]
    page.keyboard.press('Tab')
    expect(page.get_by_text('Skip to main content')).to_be_focused()
    page.get_by_role('button', name='Text to sign Enter').click()
    page.get_by_role('region', name='Communication workspace').get_by_role('textbox').fill('hello thank you unsupported')
    page.get_by_role('button', name='Play signs', exact=True).click()
    expect(page.get_by_text('Unsupported input: unsupported')).to_be_visible()
    expect(page.locator('.sign-video')).to_have_count(0)
    page.get_by_role('button', name='Play matched signs only').click()
    expect(page.get_by_text('Sign 1 of 2 Hello')).to_be_visible()
    expect(page.get_by_text('Sign 2 of 2 Thank you')).to_be_visible(timeout=10_000)
    expect(page.get_by_text('Finished Thank you')).to_be_visible(timeout=10_000)
    page.get_by_role('button', name='Add message to conversation').click()
    expect(page.locator('.timeline')).to_contain_text('hello thank you unsupported')
    page.get_by_text('Alternate Hello recording').click()
    alternate = page.get_by_label('INCLUDE Hello recording')
    expect(alternate).to_be_visible()
    assert alternate.evaluate('video => video.play().then(() => video.duration > .5)')
    page.get_by_text('Alternate Hello recording').click()
    page.wait_for_function("() => document.querySelector('.recording-example').paused")

    page.get_by_label('Language', exact=True).select_option('te-IN')
    page.get_by_role('region', name='Communication workspace').get_by_role('textbox').fill('నమస్తే')
    page.get_by_role('button', name='సంకేతాలను చూపించు').click()
    expect(page.get_by_text('Sign 1 of 1 నమస్తే')).to_be_visible()
    page.get_by_role('button', name='Stop', exact=True).click()
    expect(page.locator('.sign-video')).to_have_count(0)

    page.get_by_label('Language', exact=True).select_option('hi-IN')
    page.get_by_role('region', name='Communication workspace').get_by_role('textbox').fill('शुभ रात्रि')
    with page.expect_response(lambda response: response.url.endswith('/signs/GOODNIGHT.mp4')) as asset:
        page.get_by_role('button', name='संकेत चलाएँ').click()
    assert asset.value.ok
    expect(page.get_by_text('Sign 1 of 1 शुभ रात्रि')).to_be_visible()
    page.get_by_role('button', name='Voice to sign Speak').click()
    expect(page.get_by_role('button', name='Start microphone')).to_be_disabled()
    page.get_by_role('checkbox').check()
    page.get_by_role('button', name='Start microphone').click()
    expect(page.get_by_role('region', name='Communication workspace').get_by_role('textbox')).to_have_value('धन्यवाद')
    assert page.evaluate('window.recognitionLanguage') == 'hi-IN'
    page.get_by_role('button', name='संकेत चलाएँ').click()
    expect(page.get_by_text('Sign 1 of 1 धन्यवाद')).to_be_visible()
    for locale, spoken in [('te-IN', 'ధన్యవాదాలు'), ('en-IN', 'thank you')]:
        page.get_by_label('Language', exact=True).select_option(locale)
        page.get_by_role('checkbox').check()
        page.get_by_role('button', name='Start microphone').click()
        expect(page.get_by_role('region', name='Communication workspace').get_by_role('textbox')).to_have_value(spoken)
        assert page.evaluate('window.recognitionLanguage') == locale
    page.get_by_role('button', name='Sign dictionary Search').click()
    page.get_by_label('Search English, Hindi or Telugu').fill('ఆసుపత్రి')
    expect(page.get_by_text('1 recording found')).to_be_visible()
    with page.expect_response(lambda response: response.url.endswith('/signs/HOSPITAL.mp4')) as asset:
        page.get_by_role('button', name='Hospital', exact=True).click()
    assert asset.value.ok
    expect(page.get_by_role('heading', name='Hospital')).to_be_visible()
    page.get_by_role('button', name='Close recording').click()
    expect(page.get_by_label('Dictionary recording: Hospital')).to_have_count(0)
    page.get_by_role('button', name='Text to sign Enter').click()
    page.get_by_text('Supported words').click()
    page.get_by_label('Search English, Hindi or Telugu').fill('bus')
    page.get_by_role('button', name='Bus', exact=True).click()
    page.get_by_role('button', name='Insert into input').click()
    expect(page.get_by_role('region', name='Communication workspace').get_by_role('textbox')).to_have_value('Bus')
    page.get_by_label('Add text manually').fill('Hello')
    page.get_by_role('button', name='Add text to draft').click()
    page.get_by_label('Language', exact=True).select_option('te-IN')
    page.get_by_label('Add text manually').fill('ధన్యవాదాలు')
    page.get_by_role('button', name='Add text to draft').click()
    page.get_by_role('button', name='Speak draft').click()
    assert page.evaluate('window.spokenParts.slice(-2)') == [['en-IN', 'Hello'], ['te-IN', 'ధన్యవాదాలు']]
    page.get_by_role('button', name='Clear draft').click()
    page.get_by_role('button', name='Clear history').click()
    expect(page.locator('.timeline')).to_be_empty()
    assert not errors, errors
    context.close()
    print('PASS mobile layout, keyboard focus, axe checks, sequential video, Telugu text, English/Hindi/Telugu speech adapter and private history')


def camera_check(browser):
    context = browser.new_context(permissions=['camera'])
    page = context.new_page()
    violations = []
    requests = []
    cdp = context.new_cdp_session(page)
    cdp.send('Performance.enable')
    page.on('console', lambda message: violations.append(message.text)
            if 'Content Security Policy' in message.text else None)
    page.on('request', lambda request: requests.append(request.url))
    page.add_init_script(SPEECH_DOUBLE)
    page.add_init_script("""window.signTiming = [];
      new PerformanceObserver(list => {
        window.signTiming.push(...list.getEntries().map(e => [e.name, e.duration]));
      }).observe({entryTypes: ['measure']});""")
    page.goto(ORIGIN)
    expect(page.get_by_role('button', name='Start camera')).to_be_disabled()
    assert not any('/models/isl-v2' in url for url in requests)
    page.get_by_label('Recognition model').select_option('legacy')
    page.get_by_role('button', name='Enable recognition experiment').click()
    expect(page.get_by_role('button', name='Start camera')).to_be_enabled()
    page.get_by_label('Language', exact=True).select_option('hi-IN')
    page.get_by_text('Recognize a local video clip').click()
    expect(page.locator('input[type=file]')).to_be_enabled()
    page.locator('input[type=file]').set_input_files(ROOT / 'public/signs/SORRY.mp4')
    expect(page.get_by_text('Review the suggested sign.')).to_be_visible(timeout=60_000)
    expect(page.locator('.result strong')).to_have_text('माफ़ कीजिए')
    assert page.evaluate('window.lastUtterance === undefined')
    expect(page.get_by_role('button', name='Speak draft')).to_be_disabled()
    page.get_by_role('button', name='Confirm and add to draft').click()
    expect(page.get_by_label('Entry 1', exact=True)).to_have_value('माफ़ कीजिए')
    page.get_by_role('button', name='Speak draft').click()
    assert page.evaluate('window.lastUtterance') == 'माफ़ कीजिए'
    page.get_by_role('button', name='Save message').click()
    expect(page.locator('.timeline')).to_contain_text('माफ़ कीजिए')

    page.get_by_role('button', name='Start camera').click()
    expect(page.get_by_text('Camera ready.', exact=False)).to_be_visible(timeout=40_000)
    handle = page.locator('video').evaluate_handle('video => video.srcObject')
    page.get_by_role('button', name='Capture sign').click()
    page.get_by_role('button', name='Finish capture').click()
    expect(page.get_by_text('No confident match.', exact=False)).to_be_visible(timeout=10_000)
    page.get_by_role('button', name='Skip sign').click()
    page.get_by_role('checkbox', name='Offer live suggestions').check()
    expect(page.locator('.result strong')).to_have_text('माफ़ कीजिए', timeout=25_000)
    print('PASS automatic live result from a replayed camera stream', flush=True)
    for name in ('SignConnect tracker', 'SignConnect classifier'):
        values = sorted(duration for measure, duration in page.evaluate('window.signTiming') if measure == name)
        assert values, name
        index = (len(values) - 1) * .95
        lower = int(index)
        p95 = values[lower] + (values[min(lower + 1, len(values) - 1)] - values[lower]) * (index - lower)
        print(f'{name}: n={len(values)} p50={median(values):.2f}ms p95={p95:.2f}ms', flush=True)
    metrics = {item['name']: item['value'] for item in cdp.send('Performance.getMetrics')['metrics']}
    print(f"Browser JS heap sample (excludes WASM/GPU/decoder memory): {metrics['JSHeapUsedSize']/2**20:.2f} MiB", flush=True)
    page.get_by_role('button', name='Disable recognition experiment').click()
    expect(page.get_by_role('button', name='Start camera')).to_be_disabled()
    expect(page.get_by_text('The recognition experiment is off.')).to_be_visible()
    assert handle.evaluate("stream => stream.getTracks().every(track => track.readyState === 'ended')")
    page.get_by_role('button', name='Text to sign Enter').click()
    assert handle.evaluate("stream => stream.getTracks().every(track => track.readyState === 'ended')")
    assert not violations, violations
    assert all(url.startswith((ORIGIN, 'blob:', 'data:')) for url in requests), requests
    context.close()
    print('PASS actual WASM tracking and recognition on a local ISL clip, camera startup and abstention, localized result, speech adapter and camera cleanup')


def cross_dataset_check(browser):
    context = browser.new_context(permissions=['camera'])
    page = context.new_page()
    requests, violations = [], []
    page.on('request', lambda request: requests.append(request.url))
    page.on('console', lambda message: violations.append(message.text)
            if 'Content Security Policy' in message.text else None)
    page.add_init_script("""window.crossTiming = [];
      new PerformanceObserver(list => {
        window.crossTiming.push(...list.getEntries().map(e => [e.name, e.duration]));
      }).observe({entryTypes: ['measure']});""")
    page.goto(ORIGIN)
    expect(page.get_by_label('Recognition model')).to_have_value('cross-dataset')
    expect(page.get_by_role('button', name='Start camera')).to_be_disabled()
    assert not any('/models/isl-v2' in url for url in requests)
    page.get_by_role('button', name='Enable recognition experiment').click()
    expect(page.get_by_role('button', name='Start camera')).to_be_enabled(timeout=20_000)
    expect(page.get_by_label('Recognition model')).to_be_enabled()
    page.get_by_text('Recognize a local video clip').click()
    clip = page.locator('input[type=file]')
    clip.set_input_files(ROOT / 'public/signs/HELLO.mp4')
    expect(page.locator('.result strong')).to_have_text('Hello', timeout=40_000)
    clip.set_input_files(ROOT / 'public/signs/SORRY.mp4')
    expect(page.get_by_text('No confident match.', exact=False)).to_be_visible(timeout=40_000)
    expect(page.get_by_role('heading', name='Unknown sign')).to_be_visible()
    expect(page.get_by_role('button', name='Confirm and add to draft')).to_be_disabled()
    page.get_by_label('Corrected sign or text').fill('Sorry')
    page.get_by_role('button', name='Confirm and add to draft').click()
    expect(page.get_by_label('Entry 1', exact=True)).to_have_value('Sorry')
    page.get_by_role('button', name='Remove entry 1').click()
    page.get_by_role('button', name='Start camera').click()
    expect(page.get_by_text('Camera ready.', exact=False)).to_be_visible(timeout=30_000)
    stream = page.locator('video').evaluate_handle('video => video.srcObject')
    page.get_by_role('checkbox', name='Offer live suggestions').check()
    expect(page.locator('.result strong')).to_have_text('Hello', timeout=35_000)
    cdp = context.new_cdp_session(page)
    cdp.send('Performance.enable')
    metrics = {item['name']: item['value'] for item in cdp.send('Performance.getMetrics')['metrics']}
    for label in ('SignConnect tracker', 'SignConnect classifier'):
        values = sorted(value for name, value in page.evaluate('window.crossTiming') if name == label)
        assert values, label
        index = (len(values)-1)*.95
        lo = int(index)
        p95 = values[lo]+(values[min(lo+1,len(values)-1)]-values[lo])*(index-lo)
        print(f'V2.6 {label}: n={len(values)} p50={median(values):.2f}ms p95={p95:.2f}ms', flush=True)
    print(f"V2.6 JS heap sample: {metrics['JSHeapUsedSize']/2**20:.2f} MiB", flush=True)
    page.get_by_role('button', name='Disable recognition experiment').click()
    expect(page.get_by_role('button', name='Start camera')).to_be_disabled()
    assert stream.evaluate("stream => stream.getTracks().every(track => track.readyState === 'ended')")
    assert not violations, violations
    assert any('/models/isl-v26-research.json' in url for url in requests)
    assert not any('/models/isl-v25-research.json' in url for url in requests)
    assert all(url.startswith((ORIGIN,'blob:','data:')) for url in requests), requests
    context.close()
    print('PASS V2.6 model, isolated Hello clip and live replay, unsupported Sorry clip and shutdown', flush=True)


def avatar_check(browser):
    context = browser.new_context(viewport={'width': 390, 'height': 820})
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.goto(ORIGIN)
    page.get_by_role('button', name='Text to sign Enter').click()
    page.get_by_label('Display', exact=True).select_option('avatar')
    page.get_by_role('region', name='Communication workspace').get_by_role('textbox').fill('Hello')
    with page.expect_response(lambda response: response.url.endswith('/avatar-previews/HELLO.glb')) as asset:
        page.get_by_role('button', name='Play signs', exact=True).click()
    assert asset.value.ok
    expect(page.locator('.avatar canvas')).to_be_visible()
    expect(page.get_by_text('Finished Hello')).to_be_visible(timeout=40_000)
    expect(page.locator('.avatar canvas')).to_have_count(0)
    assert not errors, errors
    context.close()
    print('PASS opt-in avatar asset load, WebGL rendering, animation completion and disposal')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--avatar', action='store_true', help='Check the separate dist-avatar build')
    parser.add_argument('--dist', default='dist-avatar', help='Build directory used with --avatar')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        fixture = Path(temp) / 'sign.y4m'
        subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-i', str(ROOT / 'public/signs/SORRY.mp4'),
                        '-vf', 'scale=384:218,fps=24', '-pix_fmt', 'yuv420p', str(fixture)], check=True)
        with (Path(temp) / 'preview.log').open('w+') as log, sync_playwright() as playwright:
            command = ['node', 'node_modules/vite/bin/vite.js', 'preview',
                       '--host', '127.0.0.1', '--port', '4187', '--strictPort']
            if args.avatar:
                command += ['--outDir', args.dist]
            server = subprocess.Popen(command, cwd=ROOT, stdout=log, stderr=log)
            browser = None
            try:
                from time import sleep
                for _ in range(50):
                    try:
                        with urlopen(ORIGIN, timeout=.3):
                            break
                    except OSError:
                        sleep(.1)
                else:
                    log.seek(0)
                    raise RuntimeError(log.read())
                browser = playwright.chromium.launch(
                    executable_path=os.environ.get('CHROMIUM_EXECUTABLE'),
                    args=['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream',
                          f'--use-file-for-fake-video-capture={fixture}'])
                if args.avatar:
                    avatar_check(browser)
                else:
                    web_checks(browser)
                    camera_check(browser)
                    browser.close()
                    hello = Path(temp) / 'hello.y4m'
                    subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-i', str(ROOT / 'public/signs/HELLO.mp4'),
                                    '-vf', 'scale=384:218,fps=24', '-pix_fmt', 'yuv420p', str(hello)], check=True)
                    browser = playwright.chromium.launch(
                        executable_path=os.environ.get('CHROMIUM_EXECUTABLE'),
                        args=['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream',
                              f'--use-file-for-fake-video-capture={hello}'])
                    cross_dataset_check(browser)
            finally:
                if browser:
                    browser.close()
                server.terminate()
                server.wait(timeout=10)


if __name__ == '__main__':
    main()

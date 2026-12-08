"""Exercise the shipped reader in Chromium on file://; clipboard APIs are stubbed.

Run with --browser /path/to/chrome --out /private/qa-directory.
Requires Playwright Python; generation and normal reader use do not require it.
"""
from pathlib import Path
import argparse
import json
import sys
import shutil
from playwright.sync_api import sync_playwright

REPO=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(REPO/'scripts'))
from build_html_schematic import build
from check_schematic_delivery import audit
from reader_fixture import write_fixture


def run(browser_path,output):
    output.mkdir(parents=True,exist_ok=True)
    src,data=write_fixture(output/'source');site=output/'site';site.mkdir(exist_ok=True)
    assets=REPO/'assets/html-reader'
    for name in ('design-nav.css','design-nav.js'):shutil.copyfile(assets/name,site/name)
    scheme=(assets/'scheme.html').read_text(encoding='utf-8')
    replacements={'PROJECT_TITLE':'阅读器测试电路','REVISION':'UI TEST','DESIGN_SCOPE':'仅为模板显示检查，不对应真实板卡。',
                  'EDITABLE_ARCHITECTURE_SVG':'<svg viewBox="0 0 900 160" role="img"><rect x="10" y="10" width="250" height="100" rx="6" fill="white" stroke="#1769e0"/><text x="40" y="65">控制器与外设测试框图</text></svg>',
                  'CONTROLLERS_AND_PERIPHERALS':'<p>以当前板卡实际需求填写；测试页面仅检查布局。</p>',
                  'PIN_DIAGRAM_AND_BUDGET':'<p>逐引脚定义与资源预算。</p>','POWER_TREE_AND_BUDGET':'<p>本板电源树及工作模式预算。</p>',
                  'EVIDENCE_AND_OPEN_ITEMS':'<p>测试电路；未实施电气设计。</p>'}
    for key,value in replacements.items():scheme=scheme.replace('{{'+key+'}}',value)
    (site/'index.html').write_bytes(scheme.encode('utf-8'))
    build(src,data,site/'schematic.html',scheme='index.html',overwrite=True)
    errors=[];checks=[]
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=str(browser_path),headless=True)
        context=browser.new_context(viewport={'width':1440,'height':1000},accept_downloads=True)
        context.add_init_script("Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:async t=>{window.__copied=(window.__copied||[]).concat([t]);}}});")
        page=context.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto((site/'index.html').as_uri());page.screenshot(path=str(output/'scheme.png'))
        assert page.locator('.sidebar').bounding_box()['x']==0
        page.locator('.doc-nav a').filter(has_text='原理图设计').click()
        assert page.locator('svg#svg-board').count()==1
        assert page.locator('#svg-board [data-panel]').count()==3
        assert page.locator('.sidebar').is_visible()
        page.screenshot(path=str(output/'whole-board.png'));checks.append('left_navigation_single_sheet')
        page.locator('svg text[data-net="ADC_IN"]').first.click()
        expected=page.locator('#svg-board [data-net="ADC_IN"],#svg-board [data-wire="ADC_IN"]').count()
        assert expected>4 and page.locator('#svg-board .selected').count()==expected
        assert page.locator('#svg-board .selected').evaluate_all('(es)=>es.every(e=>e.dataset.net==="ADC_IN"||e.dataset.wire==="ADC_IN")')
        page.locator('.toc [data-module="input"]').click()
        assert page.locator('#svg-board .selected').count()==expected
        assert page.locator('#svg-board [data-panel]').evaluate_all('(es)=>es.every(e=>getComputedStyle(e).display!=="none")')
        page.locator('svg [data-panel="input"] text[data-net="ADC_IN"]').dblclick()
        assert page.locator('#net-dialog').is_visible()
        assert page.locator('#locations button').count()==3
        page.locator('#copy-net').click();page.wait_for_function('window.__copied?.at(-1)==="ADC_IN"')
        page.locator('#copy-endpoints').click();page.wait_for_function('window.__copied?.at(-1).includes("U1\\t4\\tADC\\tADC_IN")')
        page.locator('#locations button').filter(has_text='U1.4').click();assert page.locator('#section').input_value()=='mcu'
        page.screenshot(path=str(output/'mcu-detail.png'));checks.append('exact_cross_module_net_highlight_and_endpoint_navigation')
        page.locator('svg text[data-net="ADC_IN"]').first.click();page.keyboard.press('c');page.wait_for_function('window.__copied?.at(-1)==="ADC_IN"')
        page.locator('svg text[data-package-code]').click();page.keyboard.press('c');page.wait_for_function('window.__copied?.at(-1)==="C12345"')
        before=page.evaluate('window.__copied.length');page.locator('#net-search').fill('');page.locator('#net-search').press('c')
        assert page.locator('#net-search').input_value()=='c';assert page.evaluate('window.__copied.length')==before
        checks.append('network_and_code_copy_correct_payload_no_typing_hijack')
        page.locator('#net-search').fill('U1');page.locator('#find').click();assert page.locator('#component-dialog').is_visible()
        page.locator('#copy-component').click();page.wait_for_function('window.__copied?.at(-1).includes("U1\\t")');page.locator('[data-close="component-dialog"]').click()
        page.locator('#clear').click();assert page.locator('#svg-board .selected').count()==0
        page.locator('#fit').click();z=float(page.locator('#zoom-input').input_value());page.locator('#plus').click();assert float(page.locator('#zoom-input').input_value())>z
        page.locator('#export-menu summary').click()
        with page.expect_download() as info:page.locator('#svg-download').click()
        exported=output/'downloaded.svg';info.value.save_as(exported)
        assert audit(exported.read_text(encoding='utf-8'),json.loads(data.read_text(encoding='utf-8')))['status']=='passed'
        checks.append('component_details_clear_zoom_export')
        # file:// environments may lack Clipboard API; exercise the legacy path too.
        page.evaluate("Object.defineProperty(navigator,'clipboard',{configurable:true,value:undefined});document.execCommand=()=>{window.__fallbackText=document.activeElement.value;return true;};")
        page.locator('svg text[data-net="ADC_IN"]').first.click();page.locator('#copy-selection').click()
        page.wait_for_function('window.__fallbackText==="ADC_IN"');assert page.locator('#copy-manual').is_hidden()
        checks.append('missing_clipboard_api_legacy_fallback')
        # Explicitly verify denied API plus denied legacy command, never a fake success.
        page.evaluate("Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:async()=>{throw Error('test denied')}}});document.execCommand=()=>false;")
        page.locator('svg text[data-net="ADC_IN"]').first.click();page.locator('#copy-selection').click()
        page.wait_for_function('document.getElementById("copy-manual").hidden===false')
        assert page.locator('#copy-manual').input_value()=='ADC_IN'
        assert '已复制' not in page.locator('#copy-message').inner_text()
        checks.append('denied_clipboard_manual_fallback')
        page.set_viewport_size({'width':390,'height':844});page.reload()
        assert page.locator('body').evaluate('(e)=>e.classList.contains("sidebar-collapsed")')
        page.locator('#sidebar-toggle').click();assert page.locator('.sidebar').is_visible()
        page.screenshot(path=str(output/'mobile-nav.png'));checks.append('mobile_navigation')
        browser.close()
    assert not errors,errors
    result={'status':'passed','checks':checks,'javascript_errors':errors,'clipboard_scope':'Actual browser gestures with Clipboard API success/denial stubs; no OS clipboard claim','drawing_scope':'Synthetic connected circuit only; not a real MCU/FOC electrical validation'}
    (output/'browser-check.json').write_bytes((json.dumps(result,ensure_ascii=False,indent=2)+'\n').encode('utf-8'))
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--browser',required=True,type=Path);p.add_argument('--out',required=True,type=Path);a=p.parse_args();run(a.browser,a.out)

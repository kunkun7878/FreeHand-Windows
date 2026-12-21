"""The usage bar under the composer: turns and steps, tokens and cache reads, context share, session age."""
from __future__ import annotations

import time

import test_web_e2e as e2e
import test_workbench as wb
from test_web_workbench import start

chrome_page = e2e.chrome_page
client = wb.client


def test_session_age_comes_from_the_created_stamp():
    from freehand.control import _session_age_s
    assert _session_age_s({}) is None
    assert _session_age_s({"created": "not a stamp"}) is None
    stamp = time.strftime("%Y-%m-%dT%H:%M:%S%z", time.localtime(time.time() - 120))
    age = _session_age_s({"created": stamp})
    assert age is not None and 115 <= age <= 130, age


def test_the_bar_shows_turns_steps_pace_tokens_cache_context_and_time(client, chrome_page):
    page = chrome_page
    sid = wb.create(client, True)
    start(page, client, sid)
    # the live state carries the tally the bar draws from
    assert page.eval("typeof view.state.turns === 'number' && view.state.turns >= 0"
                     " && typeof view.state.steps === 'number' && typeof view.state.elapsed_s === 'number'") is True
    page.eval("freehandLanguage('en')")
    page.eval("setState({...view.state, turns: 21, steps: 452, tool_calls: 7, input_tokens: 139000000,"
              " output_tokens: 1200000, cached_tokens: 134830000, model_latency_s: 8000,"
              " context_tokens: 59000, context_window: 100000, context_share: 0.59, elapsed_s: 3725,"
              " cost: '$1.23'})")
    assert page.eval("$('meter').hidden") is False
    text = page.eval("$('meter').textContent")
    assert "21 turns · 452 steps · 150 tok/s" in text, text
    assert "140.2M tok · 97% cached" in text, text
    assert "59%" in text, text
    assert "1h 2m" in text, text
    # the context ring is filled to the share
    assert page.eval("document.querySelector('#meter .m-ring').style.getPropertyValue('--share')") == "59"
    page.eval("freehandLanguage('zh')")
    page.wait_for("$('meter').textContent.includes('轮')")
    zh = page.eval("$('meter').textContent")
    assert "21 轮 452 59%" not in zh
    assert "21 轮 452 步" in zh and "150 tok/s" in zh, zh
    assert "140.2M tok · 缓存命中 97%" in zh, zh
    page.eval("freehandLanguage('en')")
    # no session: the bar is hidden
    page.eval("setState(null)")
    assert page.eval("$('meter').hidden") is True

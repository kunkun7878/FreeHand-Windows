"""Native <select> drop-downs follow the theme, so their list is never light text on white in the dark theme."""
from __future__ import annotations

import test_web_e2e as e2e
import test_workbench as wb
from test_web_workbench import start

chrome_page = e2e.chrome_page
client = wb.client


def test_select_dropdown_options_take_the_theme_background_and_ink(client, chrome_page):
    page = chrome_page
    sid = wb.create(client, True)
    start(page, client, sid)
    for theme in ("dark", "light"):
        page.eval(f"applyTheme('{theme}')")
        info = page.eval("""(() => {
          const host = document.createElement('div');
          host.className = 'workbench';
          const select = document.createElement('select');
          const option = document.createElement('option');
          option.textContent = 'A model'; select.append(option);
          host.append(select); document.body.append(host);
          const probe = document.createElement('span');
          probe.style.backgroundColor = 'var(--raised)'; probe.style.color = 'var(--ink)';
          document.body.append(probe);
          const raised = getComputedStyle(probe).backgroundColor, ink = getComputedStyle(probe).color;
          probe.remove();
          const s = getComputedStyle(select), o = getComputedStyle(option);
          const out = {scheme: s.colorScheme, background: o.backgroundColor, color: o.color,
                       raised, ink, selectBackground: s.backgroundColor};
          host.remove();
          return out;
        })()""")
        assert info["scheme"] == theme, info
        assert info["background"] == info["raised"] and info["background"] != "rgba(0, 0, 0, 0)", info
        assert info["color"] == info["ink"], info

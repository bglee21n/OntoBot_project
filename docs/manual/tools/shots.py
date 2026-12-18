"""매뉴얼 화면 촬영 공통 부분 — Playwright(설치된 Edge)로 실제 화면을 찍는다.

사진은 ``docs/manual/user/images/<장>/<이름>.png`` 에 저장한다. 본문(Markdown)이 이 경로를 그대로 쓴다.
번호 표시(``mark``)는 화면 위에 빨간 테두리와 동그라미 번호를 잠시 그렸다가 찍고 지운다 — 앱 코드를
바꾸지 않는다.
"""

from __future__ import annotations

import os
import time
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from playwright.sync_api import Browser, Locator, Page, sync_playwright

IMAGES = Path(__file__).resolve().parents[1] / "user" / "images"
BASE = os.environ.get("ONTOBOT_MANUAL_URL", "http://localhost:5173")
VIEWPORT = {"width": 1280, "height": 800}


def password() -> str:
    pw = os.environ.get("ONTOBOT_MANUAL_PASSWORD")
    if not pw:
        raise SystemExit("ONTOBOT_MANUAL_PASSWORD 를 주세요")
    return pw


_MARK_JS = """
(items) => {
  const made = [];
  for (const it of items) {
    const r = it.rect;
    const box = document.createElement('div');
    box.className = '__manual_mark';
    Object.assign(box.style, {
      position: 'absolute', left: (r.x - 4) + 'px', top: (r.y - 4) + 'px',
      width: (r.width + 8) + 'px', height: (r.height + 8) + 'px', border: '3px solid #e11d48',
      borderRadius: '6px', zIndex: 99998, pointerEvents: 'none', boxSizing: 'border-box',
    });
    document.body.appendChild(box);
    made.push(box);
    if (it.n !== null) {
      const b = document.createElement('div');
      b.className = '__manual_mark';
      b.textContent = String(it.n);
      let left = it.side === 'right' ? r.x + r.width + 6 : r.x - 30;
      let top = r.y - 14;
      if (it.side === 'below') { left = r.x + r.width / 2 - 13; top = r.y + r.height + 6; }
      Object.assign(b.style, {
        position: 'absolute', left: Math.max(2, left) + 'px', top: top + 'px',
        width: '26px', height: '26px', borderRadius: '13px', background: '#e11d48', color: '#fff',
        font: 'bold 15px/26px sans-serif', textAlign: 'center', zIndex: 99999, pointerEvents: 'none',
        boxShadow: '0 1px 3px rgba(0,0,0,.4)',
      });
      document.body.appendChild(b);
      made.push(b);
    }
  }
  return made.length;
}
"""


# 앱의 확인 창은 화면 안 대화상자다(components/feedback — window.confirm 아님).
# 기본 확인 창처럼 문구를 남기고 바로 "확인"(마지막 단추)을 누른다.
AUTO_CONFIRM_JS = """
new MutationObserver(() => {
  const d = document.querySelector('[role=alertdialog]');
  if (!d || d.dataset.captured) return;
  d.dataset.captured = '1';
  const msg = d.querySelector('#confirm-message')?.textContent ?? '';
  if (window.__captureDialog) window.__captureDialog(msg);
  setTimeout(() => d.querySelector('.dialog-actions button:last-child')?.click(), 0);
}).observe(document, { childList: true, subtree: true });
"""


def row_action(row: Any, label: str) -> None:
    """표 행의 ⋯ 메뉴를 열고 동작을 고른다(components/page RowMenu).

    메뉴는 스크롤하면 닫힌다 — 클릭이 단추를 화면 안으로 스크롤하면 늦게 온 scroll 이벤트가 방금 연 메뉴를 닫으므로
    먼저 단추를 화면에 들여 놓고 기다린 뒤 누른다.
    """
    button = row.locator(".row-menu-button")
    button.scroll_into_view_if_needed()
    row.page.wait_for_timeout(300)
    button.click()
    row.page.get_by_role("menuitem", name=label, exact=True).click()


def tab(page: Page, name: str, wait: int = 600) -> None:
    """버전 상세 같은 화면의 탭을 고른다(`[role=tab]`, 이름 앞부분 — 탭에 개수 표시가 붙는다)."""
    page.locator("[role=tab]", has_text=name).first.click()
    page.wait_for_timeout(wait)


def open_dialog(page: Page, label: str, wait: int = 500) -> Locator:
    """머리의 "+ 만들기" 단추를 눌러 대화상자를 열고 그 상자를 돌려준다(components/Dialog)."""
    page.get_by_role("button", name=label).first.click()
    page.wait_for_timeout(wait)
    return page.locator(".dialog-backdrop .dialog").last


def admin(page: Page, section: str = "", wait: int = 1200) -> None:
    """관리 하위 화면 — ''(개요)·users·groups·api-keys·audit·trace."""
    go(page, f"/admin/{section}" if section else "/admin", wait)


class Shooter:
    def __init__(self, browser: Browser, chapter: str, root: Path | None = None) -> None:
        self.browser = browser
        self.dir = (root or IMAGES) / chapter
        self.dir.mkdir(parents=True, exist_ok=True)
        self.count = 0
        self.dialogs: list[str] = []

    @contextmanager
    def as_user(self, username: str | None, viewport: dict[str, int] | None = None) -> Iterator[Page]:
        # 매뉴얼 사진은 늘 밝은 화면(화이트 모드) — 앱은 OS 다크 설정을 따르므로 명시한다.
        ctx = self.browser.new_context(
            viewport=viewport or VIEWPORT, locale="ko-KR", color_scheme="light"
        )
        ctx.expose_binding("__captureDialog", lambda _src, msg: self.dialogs.append(msg))
        ctx.add_init_script(AUTO_CONFIRM_JS)
        page = ctx.new_page()
        page.set_default_timeout(30_000)
        # 브라우저 기본 확인 창(배포 콘솔 등에 남은 것)도 문구를 남기고 "확인"을 누른다.
        page.on("dialog", lambda d: (self.dialogs.append(d.message), d.accept()))
        if username:
            login(page, username)
        try:
            yield page
        finally:
            ctx.close()

    def shot(
        self,
        page: Page,
        name: str,
        *,
        marks: Sequence[tuple[Any, int | None] | tuple[Any, int | None, str]] = (),
        full: bool = False,
        clip: Locator | None = None,
        pad: int = 12,
        region: dict[str, float] | None = None,
    ) -> Path:
        """한 장 찍는다. ``marks`` 는 (선택자 또는 Locator, 번호[, 'right']) — 번호가 None 이면 테두리만."""
        page.wait_for_timeout(300)
        items = []
        for m in marks:
            target, n = m[0], m[1]
            side = m[2] if len(m) > 2 else "left"
            loc = page.locator(target) if isinstance(target, str) else target
            loc = loc.first
            if not loc.count():
                continue  # 찍기 직전에 사라진 요소(진행 단계 등)
            loc.scroll_into_view_if_needed(timeout=3000)
            box = loc.bounding_box(timeout=3000)
            if box:
                # 문서 좌표로 바꿔 둔다 — 다음 표시가 스크롤해도 어긋나지 않게.
                sy = page.evaluate("window.scrollY")
                sx = page.evaluate("window.scrollX")
                box = {**box, "x": box["x"] + sx, "y": box["y"] + sy}
                items.append({"rect": box, "n": n, "side": side})
        if items:
            page.evaluate(_MARK_JS, items)
        path = self.dir / f"{name}.png"
        try:
            if clip is not None:
                cbox = clip.first.bounding_box()
                assert cbox, f"{name}: 영역을 찾지 못했습니다"
                cbox = {**cbox, "y": cbox["y"] + page.evaluate("window.scrollY")}
            if region is not None or clip is not None or full:
                # 문서 전체를 찍을 때 스크롤된 채면 위에 붙는 머리·메뉴(sticky)가 문서 중간에 찍힌다 — 맨 위로 돌린다.
                page.evaluate("window.scrollTo(0, 0)")
            if region is not None:
                page.screenshot(path=str(path), full_page=True, clip=region)  # type: ignore[arg-type]
            elif clip is not None:
                page.screenshot(
                    path=str(path),
                    full_page=True,
                    clip={
                        "x": max(0, cbox["x"] - pad),
                        "y": max(0, cbox["y"] - pad),
                        "width": cbox["width"] + 2 * pad,
                        "height": cbox["height"] + 2 * pad,
                    },
                )
            elif full:
                # 긴 줄(트레이스 JSON 등)이 가로로 넘쳐도 화면 폭까지만 찍는다.
                height = page.evaluate("document.documentElement.scrollHeight")
                width = page.viewport_size["width"] if page.viewport_size else VIEWPORT["width"]
                page.screenshot(path=str(path), full_page=True, clip={"x": 0, "y": 0, "width": width, "height": height})
            else:
                page.screenshot(path=str(path))
        finally:
            page.evaluate("document.querySelectorAll('.__manual_mark').forEach(e => e.remove())")
        self.count += 1
        print(f"  [{self.dir.name}] {name}.png", flush=True)
        return path


def login(page: Page, username: str) -> None:
    page.goto(BASE + "/login")
    page.get_by_label("아이디").fill(username)
    page.get_by_label("비밀번호").fill(password())
    page.get_by_role("button", name="로그인").click()
    page.wait_for_url("**/chat**")
    page.wait_for_timeout(500)


def go(page: Page, path: str, wait: int = 1200) -> None:
    page.goto(BASE + path)
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(wait)


def ask(page: Page, question: str, *, timeout: int = 240_000) -> float:
    """채팅에 질문하고 답이 끝날 때까지 기다린다. 걸린 초를 돌려준다."""
    box = page.locator(".chat-input textarea")
    box.fill(question)
    t0 = time.time()
    box.press("Enter")
    page.wait_for_timeout(500)
    page.wait_for_selector(".chat-input textarea:not([disabled])", timeout=timeout)
    page.wait_for_timeout(700)
    return time.time() - t0


def shot_turn(s: "Shooter", page: Page, name: str, **kw: Any) -> Path:
    """마지막 질문 말풍선부터 그 답까지만 잘라 찍는다."""
    q = page.locator(".chat-thread .bubble-user").last
    a = last_answer(page)
    a.scroll_into_view_if_needed()
    qb, ab = q.bounding_box(), a.bounding_box()
    assert qb and ab
    sy = page.evaluate("window.scrollY")
    top = min(qb["y"], ab["y"]) + sy - 10
    bottom = ab["y"] + ab["height"] + sy + 10
    left = ab["x"] - 10
    width = max(qb["x"] + qb["width"], ab["x"] + ab["width"]) - ab["x"] + 20
    return s.shot(page, name, region={"x": left, "y": top, "width": width, "height": bottom - top}, **kw)


def last_answer(page: Page) -> Locator:
    return page.locator(".chat-thread > .answer").last


def run(chapters: dict[str, Any], only: Sequence[str]) -> None:
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge")
        try:
            for key, fn in chapters.items():
                if only and key not in only:
                    continue
                print(f"== {key}", flush=True)
                fn(Shooter(browser, key))
        finally:
            browser.close()

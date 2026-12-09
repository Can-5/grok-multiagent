"""OpenMaus benzeri sanal PC / tarayıcı otomasyon aracı.

Playwright ASYNC API'ı, ayrı bir arkaplan iş parçacığında çalışan sabit bir
asyncio döngüsü üzerinden yönetir. Bu sayede FastAPI endpointleri (farklı
event loop'larda çalışabilir) aynı tarayıcı nesnelerini güvenle paylaşabilir.
Her oturum ayrı bir tarayıcı bağlamı açar -> "sınırless bot" için eş zamanlı
çoklu tarayıcı çalıştırılabilir.
"""

from __future__ import annotations

import asyncio
import base64
import threading
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class BrowserSession:
    id: str
    browser_type: str = "chromium"
    headless: bool = True
    url: str = ""
    title: str = ""
    created_at: str = ""
    closed: bool = False
    _browser: Any = None
    _context: Any = None
    _page: Any = None


class _LoopThread(threading.Thread):
    """Dedicated event loop thread; owns all Playwright objects."""

    def __init__(self) -> None:
        super().__init__(daemon=True, name="playwright-loop")
        self.loop: asyncio.AbstractEventLoop | None = None
        self._started = threading.Event()

    def run(self) -> None:
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
        self._started.set()
        self.loop.run_forever()

    def start(self) -> None:
        super().start()
        self._started.wait()

    def submit(self, coro) -> Any:
        """Bir coroutine'ı döngüye gönderir ve sonuç için bekler."""
        if self.loop is None:
            raise RuntimeError("Playwright döngüsü başlatılmadı.")
        future = asyncio.run_coroutine_threadsafe(coro, self.loop)
        return future.result()


class BrowserTool:
    """İş parçacığı güvenli tarayıcı oturumu yöneticisi."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._sessions: dict[str, BrowserSession] = {}
        self._loop_thread = _LoopThread()
        self._loop_thread.start()
        self._pw: Any = None

    # ------------------------------------------------------------------ pw
    def _ensure_playwright(self) -> Any:
        if self._pw is None:
            from playwright.async_api import async_playwright

            self._pw = self._loop_thread.submit(async_playwright().start())
        return self._pw

    def _launcher(self, browser_type: str, pw: Any):
        return getattr(pw, browser_type)

    def launch(self, browser_type: str = "chromium", headless: bool = True) -> str:
        if browser_type not in ("chromium", "firefox", "webkit"):
            raise ValueError(f"Desteklenmeyen tarayıcı: {browser_type}")
        session_id = uuid.uuid4().hex
        session = BrowserSession(
            id=session_id,
            browser_type=browser_type,
            headless=headless,
            created_at=_now(),
        )
        with self._lock:
            self._sessions[session_id] = session
        return session_id

    def _get_page(self, session_id: str) -> BrowserSession:
        with self._lock:
            session = self._sessions.get(session_id)
        if session is None or session.closed:
            raise ValueError(f"Tarayıcı oturumu bulunamadı veya kapalı: {session_id}")
        if session._page is None:
            pw = self._ensure_playwright()
            launcher = self._launcher(session.browser_type, pw)
            session._browser = self._loop_thread.submit(launcher.launch(headless=session.headless))
            session._context = self._loop_thread.submit(session._browser.new_context())
            session._page = self._loop_thread.submit(session._context.new_page())
        return session

    def close(self, session_id: str) -> bool:
        with self._lock:
            session = self._sessions.get(session_id)
            if session is None or session.closed:
                return False
        try:
            if session._page is not None:
                try:
                    self._loop_thread.submit(session._page.close())
                except Exception:
                    pass
            if session._context is not None:
                try:
                    self._loop_thread.submit(session._context.close())
                except Exception:
                    pass
            if session._browser is not None:
                try:
                    self._loop_thread.submit(session._browser.close())
                except Exception:
                    pass
        finally:
            with self._lock:
                session.closed = True
                session._page = None
                session._context = None
                session._browser = None
        return True

    def close_all(self) -> int:
        closed = 0
        with self._lock:
            ids = list(self._sessions.keys())
        for sid in ids:
            if self.close(sid):
                closed += 1
        return closed

    # ------------------------------------------------------------------ actions (blocking, thread-safe)
    def goto(self, session_id: str, url: str) -> dict[str, Any]:
        session = self._get_page(session_id)
        page = session._page
        self._loop_thread.submit(page.goto(url, wait_until="domcontentloaded", timeout=30000))
        session.url = page.url
        try:
            session.title = self._loop_thread.submit(page.title())
        except Exception:
            session.title = ""
        return {"url": session.url, "title": session.title}

    def click(self, session_id: str, selector: str) -> dict[str, Any]:
        page = self._get_page(session_id)._page
        self._loop_thread.submit(page.click(selector, timeout=15000))
        return {"clicked": selector, "url": page.url}

    def type_text(self, session_id: str, selector: str, text: str) -> dict[str, Any]:
        page = self._get_page(session_id)._page
        self._loop_thread.submit(page.fill(selector, text, timeout=15000))
        return {"filled": selector, "value": text}

    def press_key(self, session_id: str, key: str) -> dict[str, Any]:
        page = self._get_page(session_id)._page
        self._loop_thread.submit(page.keyboard.press(key))
        return {"pressed": key, "url": page.url}

    def screenshot(self, session_id: str, full_page: bool = False) -> dict[str, Any]:
        page = self._get_page(session_id)._page
        png_bytes = self._loop_thread.submit(page.screenshot(full_page=full_page))
        return {
            "screenshot_base64": base64.b64encode(png_bytes).decode("ascii"),
            "url": page.url,
            "full_page": full_page,
        }

    def get_content(self, session_id: str) -> dict[str, Any]:
        page = self._get_page(session_id)._page
        return {
            "url": page.url,
            "title": self._loop_thread.submit(page.title()),
            "content": self._loop_thread.submit(page.content()),
        }

    def evaluate(self, session_id: str, script: str) -> Any:
        page = self._get_page(session_id)._page
        return self._loop_thread.submit(page.evaluate(script))

    def navigate(self, session_id: str, action: str) -> dict[str, Any]:
        page = self._get_page(session_id)._page
        if action == "back":
            self._loop_thread.submit(page.go_back())
        elif action == "forward":
            self._loop_thread.submit(page.go_forward())
        elif action == "refresh":
            self._loop_thread.submit(page.reload())
        else:
            raise ValueError(f"Bilinmeyen navigate eylemi: {action}")
        return {"action": action, "url": page.url}

    # ---- Batch 3: browser otomasyonu uzantıları ----
    def wait_for_selector(
        self, session_id: str, selector: str, timeout: int = 30000
    ) -> dict[str, Any]:
        page = self._get_page(session_id)._page
        self._loop_thread.submit(page.wait_for_selector(selector, timeout=timeout))
        return {"selector": selector, "url": page.url}

    def get_links(self, session_id: str) -> dict[str, Any]:
        page = self._get_page(session_id)._page
        links = self._loop_thread.submit(
            page.eval_on_selector_all(
                "a", "els => els.map(e => ({text: e.innerText.trim(), href: e.href}))"
            )
        )
        return {"links": links, "count": len(links), "url": page.url}

    def get_images(self, session_id: str) -> dict[str, Any]:
        page = self._get_page(session_id)._page
        images = self._loop_thread.submit(
            page.eval_on_selector_all(
                "img", "els => els.map(e => ({src: e.src, alt: e.alt}))"
            )
        )
        return {"images": images, "count": len(images), "url": page.url}

    def fill_form(
        self, session_id: str, fields: dict[str, str]
    ) -> dict[str, Any]:
        page = self._get_page(session_id)._page
        filled = []
        for selector, value in fields.items():
            self._loop_thread.submit(page.fill(selector, value, timeout=15000))
            filled.append({"selector": selector, "value": value})
        return {"filled": filled, "count": len(filled), "url": page.url}

    def select_dropdown(self, session_id: str, selector: str, value: str) -> dict[str, Any]:
        page = self._get_page(session_id)._page
        self._loop_thread.submit(page.select_option(selector, value, timeout=15000))
        return {"selector": selector, "value": value, "url": page.url}

    def check_checkbox(
        self, session_id: str, selector: str, checked: bool = True
    ) -> dict[str, Any]:
        page = self._get_page(session_id)._page
        locator = page.locator(selector)
        current = self._loop_thread.submit(locator.is_checked())
        if current != checked:
            self._loop_thread.submit(locator.set_checked(checked))
        return {"selector": selector, "checked": checked, "url": page.url}

    def hover(self, session_id: str, selector: str) -> dict[str, Any]:
        page = self._get_page(session_id)._page
        self._loop_thread.submit(page.hover(selector, timeout=15000))
        return {"selector": selector, "url": page.url}

    def drag_drop(
        self, session_id: str, source: str, target: str
    ) -> dict[str, Any]:
        page = self._get_page(session_id)._page
        self._loop_thread.submit(page.drag_to(source, target, timeout=15000))
        return {"source": source, "target": target, "url": page.url}

    def wait_for_navigation(
        self, session_id: str, timeout: int = 30000
    ) -> dict[str, Any]:
        page = self._get_page(session_id)._page
        self._loop_thread.submit(page.wait_for_navigation(timeout=timeout))
        return {"url": page.url, "title": self._loop_thread.submit(page.title())}

    def list_sessions(self) -> list[dict[str, Any]]:
        with self._lock:
            return [
                {
                    "id": s.id,
                    "browser_type": s.browser_type,
                    "headless": s.headless,
                    "url": s.url,
                    "title": s.title,
                    "created_at": s.created_at,
                    "closed": s.closed,
                }
                for s in self._sessions.values()
            ]

    def get_session(self, session_id: str) -> dict[str, Any] | None:
        with self._lock:
            session = self._sessions.get(session_id)
        if session is None:
            return None
        return {
            "id": session.id,
            "browser_type": session.browser_type,
            "headless": session.headless,
            "url": session.url,
            "title": session.title,
            "created_at": session.created_at,
            "closed": session.closed,
        }


browser_tool = BrowserTool()


# ---------------------------------------------------------------------------
# Özel Sanal Bilgisayar (Private Virtual Computer)
# ---------------------------------------------------------------------------

@dataclass
class VirtualComputer:
    id: str
    name: str
    status: str = "stopped"  # stopped | running
    browser_type: str = "chromium"
    created_at: str = ""
    last_used: str = ""
    browser_session_id: str | None = None


class VirtualComputerManager:
    """Kullanıcıya özel, kalıcı ve izole sanal bilgisayar yöneticisi.

    Her özel sanal bilgisayar, kendi başına bir Playwright tarayıcı oturumuna
    sahiptir ve kullanıcıya "özel masaüstü" deneyimi sunar.
    """

    def __init__(self, browser_tool: BrowserTool) -> None:
        self._browser_tool = browser_tool
        self._computers: dict[str, VirtualComputer] = {}
        self._lock = threading.RLock()

    def create(self, name: str, browser_type: str = "chromium") -> VirtualComputer:
        """Yeni özel sanal bilgisayar oluşturur (başlatılmadan önce durdurulur)."""
        if browser_type not in ("chromium", "firefox", "webkit"):
            raise ValueError(f"Desteklenmeyen tarayıcı: {browser_type}")
        computer_id = uuid.uuid4().hex
        computer = VirtualComputer(
            id=computer_id,
            name=name.strip() or f"Sanal Bilgisayar {computer_id[:6]}",
            status="stopped",
            browser_type=browser_type,
            created_at=_now(),
            last_used="",
            browser_session_id=None,
        )
        with self._lock:
            self._computers[computer_id] = computer
        return computer

    def list(self) -> list[dict[str, Any]]:
        with self._lock:
            return [
                {
                    "id": c.id,
                    "name": c.name,
                    "status": c.status,
                    "browser_type": c.browser_type,
                    "created_at": c.created_at,
                    "last_used": c.last_used,
                    "has_session": c.browser_session_id is not None,
                }
                for c in self._computers.values()
            ]

    def get(self, computer_id: str) -> VirtualComputer | None:
        with self._lock:
            return self._computers.get(computer_id)

    def start(self, computer_id: str) -> dict[str, Any]:
        """Sanal bilgisayarı başlatır ve özel bir tarayıcı oturumu açar."""
        with self._lock:
            computer = self._computers.get(computer_id)
            if computer is None:
                raise ValueError(f"Sanal bilgisayar bulunamadı: {computer_id}")
            if computer.status == "running":
                return {
                    "id": computer.id,
                    "name": computer.name,
                    "status": "running",
                    "browser_session_id": computer.browser_session_id,
                }

        # Browser oturumunu aç (kilit dışında, Playwright işlemi uzun sürebilir)
        session_id = self._browser_tool.launch(
            browser_type=computer.browser_type, headless=True
        )
        with self._lock:
            computer = self._computers[computer_id]
            computer.status = "running"
            computer.browser_session_id = session_id
            computer.last_used = _now()
        return {
            "id": computer.id,
            "name": computer.name,
            "status": "running",
            "browser_session_id": session_id,
        }

    def stop(self, computer_id: str) -> dict[str, Any]:
        """Sanal bilgisayarın tarayıcı oturumunu kapatır."""
        with self._lock:
            computer = self._computers.get(computer_id)
            if computer is None:
                raise ValueError(f"Sanal bilgisayar bulunamadı: {computer_id}")
            session_id = computer.browser_session_id

        closed = False
        if session_id:
            closed = self._browser_tool.close(session_id)

        with self._lock:
            computer = self._computers[computer_id]
            computer.status = "stopped"
            computer.browser_session_id = None
        return {"id": computer.id, "status": "stopped", "closed": closed}

    def delete(self, computer_id: str) -> dict[str, bool]:
        """Sanal bilgisayarı siler (önce durdurur)."""
        with self._lock:
            computer = self._computers.get(computer_id)
            if computer is None:
                raise ValueError(f"Sanal bilgisayar bulunamadı: {computer_id}")
            session_id = computer.browser_session_id
            del self._computers[computer_id]

        if session_id:
            self._browser_tool.close(session_id)
        return {"deleted": True}

    def screenshot(self, computer_id: str) -> dict[str, Any]:
        """Sanal bilgisayarın mevcut ekran görüntüsünü döndürür."""
        with self._lock:
            computer = self._computers.get(computer_id)
            if computer is None:
                raise ValueError(f"Sanal bilgisayar bulunamadı: {computer_id}")
            if computer.status != "running" or not computer.browser_session_id:
                raise ValueError("Sanal bilgisayar çalışmıyor.")
            session_id = computer.browser_session_id

        result = self._browser_tool.screenshot(session_id, full_page=False)
        with self._lock:
            computer = self._computers[computer_id]
            computer.last_used = _now()
        return {
            "computer_id": computer_id,
            "name": computer.name,
            "screenshot_base64": result["screenshot_base64"],
            "url": result["url"],
            "full_page": result["full_page"],
        }

    def get_content(self, computer_id: str) -> dict[str, Any]:
        with self._lock:
            computer = self._computers.get(computer_id)
            if computer is None:
                raise ValueError(f"Sanal bilgisayar bulunamadı: {computer_id}")
            if computer.status != "running" or not computer.browser_session_id:
                raise ValueError("Sanal bilgisayar çalışmıyor.")
            session_id = computer.browser_session_id
        return self._browser_tool.get_content(session_id)

    def click(self, computer_id: str, selector: str) -> dict[str, Any]:
        with self._lock:
            computer = self._computers.get(computer_id)
            if computer is None:
                raise ValueError(f"Sanal bilgisayar bulunamadı: {computer_id}")
            session_id = computer.browser_session_id
        if not session_id:
            raise ValueError("Sanal bilgisayar çalışmıyor.")
        return self._browser_tool.click(session_id, selector)

    def type_text(self, computer_id: str, selector: str, text: str) -> dict[str, Any]:
        with self._lock:
            computer = self._computers.get(computer_id)
            if computer is None:
                raise ValueError(f"Sanal bilgisayar bulunamadı: {computer_id}")
            session_id = computer.browser_session_id
        if not session_id:
            raise ValueError("Sanal bilgisayar çalışmıyor.")
        return self._browser_tool.type_text(session_id, selector, text)

    def goto(self, computer_id: str, url: str) -> dict[str, Any]:
        with self._lock:
            computer = self._computers.get(computer_id)
            if computer is None:
                raise ValueError(f"Sanal bilgisayar bulunamadı: {computer_id}")
            session_id = computer.browser_session_id
        if not session_id:
            raise ValueError("Sanal bilgisayar çalışmıyor.")
        return self._browser_tool.goto(session_id, url)

    def evaluate(self, computer_id: str, script: str) -> Any:
        with self._lock:
            computer = self._computers.get(computer_id)
            if computer is None:
                raise ValueError(f"Sanal bilgisayar bulunamadı: {computer_id}")
            session_id = computer.browser_session_id
        if not session_id:
            raise ValueError("Sanal bilgisayar çalışmıyor.")
        return self._browser_tool.evaluate(session_id, script)

    def rename(self, computer_id: str, new_name: str) -> VirtualComputer:
        with self._lock:
            computer = self._computers.get(computer_id)
            if computer is None:
                raise ValueError(f"Sanal bilgisayar bulunamadı: {computer_id}")
            computer.name = new_name.strip() or computer.name
            return computer


virtual_computer_manager = VirtualComputerManager(browser_tool)

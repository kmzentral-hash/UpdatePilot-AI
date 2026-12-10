"""Socket reservation and browser launch checks, without update operations."""

import asyncio
import errno
import io
import socket
import unittest
from contextlib import redirect_stdout
from unittest.mock import call, patch

import uvicorn

from updatepilot import server


class ServerTests(unittest.TestCase):
    def test_reserved_endpoint_is_exclusive_before_startup(self):
        with server.bind_listener(0) as listener:
            host, port = listener.getsockname()
            self.assertEqual(host, "127.0.0.1")
            self.assertGreater(port, 0)
            with self.assertRaises(OSError), server._bind(port):
                pass

    def test_busy_port_gets_a_different_endpoint_and_incumbent_remains_available(self):
        with server.bind_listener(0) as incumbent:
            incumbent.listen()
            incumbent.settimeout(1)
            host, port = incumbent.getsockname()
            with server.bind_listener(port) as replacement:
                self.assertEqual(replacement.getsockname()[0], host)
                self.assertNotEqual(replacement.getsockname()[1], port)
                with socket.create_connection((host, port), timeout=1) as client:
                    connection, _ = incumbent.accept()
                    with connection:
                        client.sendall(b"still here")
                        self.assertEqual(connection.recv(32), b"still here")

    def test_bounded_fallback_asks_os_instead_of_scanning_ports(self):
        with patch.object(
            server, "_bind", side_effect=[OSError(errno.EADDRINUSE, "busy"), "bound"]
        ) as bind:
            self.assertEqual(server.bind_listener(), "bound")
            self.assertEqual(
                bind.call_args_list, [call(server.PREFERRED_PORT), call(0)]
            )

    def test_unrelated_bind_error_is_not_swallowed(self):
        fault = OSError(errno.ENETDOWN, "network unavailable")
        with (
            patch.object(server, "_bind", side_effect=fault) as bind,
            self.assertRaises(OSError) as exc,
        ):
            server.bind_listener()
        self.assertIs(exc.exception, fault)
        bind.assert_called_once_with(server.PREFERRED_PORT)

    def test_browser_is_optional_and_uses_actual_address_after_startup(self):
        config = uvicorn.Config("local-test")
        for url in (None, "http://127.0.0.1:51234"):
            with self.subTest(url=url):
                local = server.LocalServer(config, url)

                async def start(*, instance=local, **_kwargs):
                    instance.started = True

                with (
                    patch.object(uvicorn.Server, "startup", side_effect=start),
                    patch.object(server, "Thread") as thread,
                ):
                    asyncio.run(local.startup())
                    if url is None:
                        thread.assert_not_called()
                    else:
                        thread.assert_called_once_with(
                            target=server._open_dashboard, args=(url,), daemon=True
                        )
                        thread.return_value.start.assert_called_once_with()

    def test_main_gives_uvicorn_the_same_bound_socket_and_prints_its_url(self):
        with server.bind_listener(0) as listener:
            url = f"http://127.0.0.1:{listener.getsockname()[1]}"
            with (
                patch.object(server, "bind_listener", return_value=listener),
                patch.object(server, "create_app"),
                patch.object(server, "LocalServer") as constructor,
                redirect_stdout(io.StringIO()) as output,
            ):
                self.assertEqual(server.main(["--open-browser"]), 0)
            config, browser_url = constructor.call_args.args
            self.assertEqual(config.host, "127.0.0.1")
            self.assertEqual(browser_url, url)
            self.assertFalse(config.proxy_headers)
            constructor.return_value.run.assert_called_once_with(sockets=[listener])
            self.assertIn(f"Address: {url}", output.getvalue())
            self.assertIn("Real installations disabled.", output.getvalue())


if __name__ == "__main__":
    unittest.main()

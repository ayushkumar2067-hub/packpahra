"""Run inside the MCP image with python - < mcp_server/test_server.py."""

import unittest
from unittest.mock import patch
import httpx
import server


def response(body, status=200):
    return httpx.Response(
        status, json=body, request=httpx.Request("POST", "http://verdict")
    )


class AgentChecks(unittest.TestCase):
    def setUp(self):
        self.doc = dict(
            ecosystem="npm",
            name="demo",
            version="1.0.0",
            action="allow",
            reasons=[],
            verdict_id="id",
        )
        self.proof = dict(ed25519=True, ml_dsa_65=True, chain_ok=True)

    def command(self):
        return server.safe_install_command("demo", "1.0.0")

    def test_verified_command(self):
        with patch.object(
            httpx, "post", side_effect=[response(self.doc), response(self.proof)]
        ) as post:
            self.assertIn("npm install demo@1.0.0", self.command())
            self.assertEqual(post.call_args.kwargs["json"], self.doc)
            self.assertTrue(post.call_args.args[0].endswith("/v1/verify"))

    def test_mismatched_release(self):
        for field in ("name", "version", "ecosystem", "action"):
            with (
                self.subTest(field=field),
                patch.object(
                    httpx,
                    "post",
                    return_value=response(dict(self.doc, **{field: "other"})),
                ),
            ):
                with self.assertRaises(ValueError):
                    self.command()

    def test_invalid_proof(self):
        for key in self.proof:
            with (
                self.subTest(key=key),
                patch.object(
                    httpx,
                    "post",
                    side_effect=[
                        response(self.doc),
                        response(dict(self.proof, **{key: "false"})),
                    ],
                ),
            ):
                with self.assertRaises(ValueError):
                    self.command()

    def test_withheld(self):
        for action in ("quarantine", "block"):
            with (
                self.subTest(action=action),
                patch.object(
                    httpx,
                    "post",
                    side_effect=[
                        response(dict(self.doc, action=action)),
                        response(self.proof),
                    ],
                ),
            ):
                self.assertNotIn("npm install", self.command())

    def test_pypi_identity(self):
        doc = dict(self.doc, ecosystem="pypi", name="my-project", version="1.0")
        with patch.object(
            httpx, "post", side_effect=[response(doc), response(self.proof)]
        ) as post:
            self.assertEqual(
                server.check_package("pypi", "My_Project", "v1.0")["action"], "allow"
            )
            self.assertEqual(post.call_args_list[0].kwargs["timeout"], 420)

    def test_missing(self):
        with patch.object(
            httpx, "post", return_value=response({"detail": "missing"}, 404)
        ):
            self.assertNotIn("npm install", self.command())


if __name__ == "__main__":
    unittest.main(verbosity=2)

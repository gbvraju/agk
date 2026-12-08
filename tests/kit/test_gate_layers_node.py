"""Tests of the `layers` step's TypeScript and JavaScript reader (brief #2362, ADR-0977; SPEC-0072
rules 5 and 7; REQ-079).

With an Accepted stack record whose runtime is `node`, the step reads each `.ts`, `.tsx`, `.js`,
`.jsx`, `.mjs` and `.cjs` file of a layer: a web-app `frontend` file importing `backend`, by a
relative path, an `index`, a re-export, `require`, a literal `import()` or a `tsconfig.json` path
alias, fails naming both layers and the glob, never a file; an allowed direction, a bare package,
an import inside a comment or a template string pass; a non-literal `import()` or `require()`, an
alias that resolves to no file and an undecodable file are each an `unread import` or an unread
file, never a pass; a mobile layer set is enforced the same way; adopt counts per file; `--draft`
prints the Node directions; a Python project does not read a `.ts` file. Fixtures in `tmp_path`
only: invented data (example.com), no network (a socket stub raises).
"""

from __future__ import annotations

import shutil
import socket
import sys
from pathlib import Path

import pytest

KIT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KIT_ROOT / "scripts" / "agk"))

from gates import layers  # noqa: E402

PLAYBOOKS = KIT_ROOT / "config" / "playbooks"
NODE_RECORD = (
    "# ADR-0003: Stack options\n\n- Status: Accepted\n\n"
    "1. **Options**:\n   - Option A — Parts: node 22.11.0 MIT. Why: invented.\n"
    "3. **Chosen**: Option A\n"
)
TREE = {
    "contracts/orders.ts": "export const SITE = 'https://example.com';\n",
    "backend/db.ts": "export const db = {};\n",
    "backend/index.ts": "export * from './db';\n",
    "frontend/app.tsx": "import { SITE } from '../contracts/orders';\nimport React from 'react';\n",
    "node_modules/pkg/index.js": "require('../../backend/db');\n",
    "frontend/dist/out.js": "require('../../backend/db');\n",
}
TSCONFIG = """{
  // comments and a trailing comma, as TypeScript allows
  "compilerOptions": {
    "baseUrl": ".",
    "paths": { "@server/*": ["backend/*"], "~/*": ["./*"], "@gone/*": ["nowhere/*"], },
  },
}
"""
CROSS = "(path class: frontend/**; layers: frontend to backend)"


@pytest.fixture(autouse=True)
def no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("the layers step opened a network connection")

    monkeypatch.setattr(socket, "socket", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)


def project(tmp_path: Path, work_type: str = "web-app", node: bool = True, mode: str = "init"):
    root = tmp_path / "product"
    shutil.copytree(PLAYBOOKS, root / "config" / "playbooks")
    text = f'mode = "{mode}"\n\n[delivery]\nwork_type = "{work_type}"\n'
    (root / "agk.toml").write_text(text, encoding="utf-8")
    for rel, body in TREE.items():
        write(root, rel, body)
    write(root, "tsconfig.json", TSCONFIG)
    if node:
        write(root, "docs/adr/0003-stack-options.md", NODE_RECORD)
    return root


def write(root: Path, rel: str, body: str) -> None:
    (root / rel).parent.mkdir(parents=True, exist_ok=True)
    (root / rel).write_text(body, encoding="utf-8")


def run(root: Path, capsys: pytest.CaptureFixture[str], *extra: str) -> tuple[int, str]:
    code = layers.main(["--root", str(root), *extra])
    return code, capsys.readouterr().out


def test_req079_an_allowed_direction_and_bare_packages_pass(tmp_path, capsys) -> None:
    """REQ-079: frontend may import contracts; a package lands in no layer; build folders and
    `node_modules/` are not read."""
    root = project(tmp_path)
    write(root, "frontend/more.ts", "import x from '@scope/pkg';\nconst fs = require('fs');\n")
    assert run(root, capsys) == (0, "ok layers\n")


@pytest.mark.parametrize(
    "body",
    [
        "import { db } from '../backend/db';\n",
        "import '../backend';\n",
        'export * from "../backend/db";\n',
        "export { db as store } from '../backend/db.ts';\n",
        "const { db } = require('../backend/db');\n",
        "const m = await import('../backend/db');\n",
        "import type { Row } from '@server/db';\n",
        "import {\n  db,\n  other,\n} from '~/backend/db';\n",
        "import Thing, { type A } from '../backend/db'\n",
    ],
)
def test_req079_a_disallowed_import_fails_naming_both_layers(body, tmp_path, capsys) -> None:
    """REQ-079: each import form resolves; the line names no file, module or value."""
    root = project(tmp_path)
    write(root, "frontend/app.tsx", body)
    code, out = run(root, capsys)
    assert code == 1, out
    assert "FAIL layers: SPEC-0072 rule 5: an import crosses layers in a direction" in out
    assert CROSS in out
    for value in ("app.tsx", "db", "@server", "~/"):
        assert value not in out.replace(CROSS, ""), value


def test_req079_comments_and_template_strings_are_not_read(tmp_path, capsys) -> None:
    root = project(tmp_path)
    body = (
        "// import { db } from '../backend/db';\n"
        "/* const d = require('../backend/db'); */\n"
        "const s = `import '../backend/db'`;\n"
        "const t = \"don't\";\n"
    )
    write(root, "frontend/note.ts", body)
    assert run(root, capsys) == (0, "ok layers\n")


@pytest.mark.parametrize(
    "body",
    [
        "const m = await import(name);\n",
        "const m = require(base + '/db');\n",
        "const m = await import(`../backend/${x}`);\n",
        "import { db } from '@gone/db';\n",
    ],
)
def test_req079_an_unread_import_is_never_a_pass(body, tmp_path, capsys) -> None:
    """REQ-079: a non-literal dynamic import, or an alias that resolves to no file."""
    root = project(tmp_path)
    write(root, "frontend/app.tsx", body)
    code, out = run(root, capsys)
    assert code == 1
    assert "FAIL layers: SPEC-0072 rule 5: an unread import" in out
    assert "(path class: frontend/**)" in out and "app.tsx" not in out


def test_req079_an_undecodable_file_is_unread(tmp_path, capsys) -> None:
    root = project(tmp_path)
    (root / "frontend/bad.ts").write_bytes(b"\xff\xfe import x from '../backend/db'\n")
    code, out = run(root, capsys)
    assert code == 1 and "a source file of a layer cannot be read" in out
    assert "(path class: frontend/**)" in out


MOBILE_LAYERS = """
[architecture]
layers = [
  { name = "screens", paths = ["src/screens/**"] },
  { name = "state", paths = ["src/state/**"] },
  { name = "services", paths = ["src/services/**"] },
  { name = "contracts", paths = ["src/contracts/**"] },
]
allow = [
  { from = "screens", to = "state" },
  { from = "state", to = "services" },
  { from = "services", to = "contracts" },
]
"""


def test_req079_a_mobile_layer_set_is_enforced(tmp_path, capsys) -> None:
    root = project(tmp_path, work_type="mobile")
    with (root / "config/playbooks/mobile.toml").open("a", encoding="utf-8") as fh:
        fh.write(MOBILE_LAYERS)
    write(root, "src/services/api.ts", "import { Shape } from '../contracts/shape';\n")
    write(root, "src/contracts/shape.ts", "export type Shape = { site: string };\n")
    write(root, "src/state/store.ts", "import { api } from '../services/api';\n")
    write(root, "src/screens/Home.tsx", "import { store } from '../state/store';\n")
    assert run(root, capsys) == (0, "ok layers\n")
    write(root, "src/screens/Home.tsx", "import { api } from '../services/api';\n")
    code, out = run(root, capsys)
    assert code == 1 and "(path class: src/screens/**; layers: screens to services)" in out


def test_req079_adopt_counts_each_file_for_the_baseline(tmp_path) -> None:
    """SPEC-0072 rule 7: the counts the runner's baseline holds, then ratchets."""
    root = project(tmp_path, mode="adopt")
    write(root, "frontend/app.tsx", "import '../backend/db';\nrequire(name);\n")
    assert layers.counts(root, {}) == {"frontend/app.tsx": 2}


def test_req079_the_draft_prints_node_directions(tmp_path, capsys) -> None:
    root = project(tmp_path, mode="adopt")
    code, out = run(root, capsys, "--draft")
    assert code == 0 and "no reader for node" not in out
    assert '{ from = "frontend", to = "contracts" },' in out


def test_req079_a_python_project_does_not_read_typescript(tmp_path, capsys) -> None:
    """REQ-079: no stack record is `python`, as before: the `.ts` files hold no layer file."""
    root = project(tmp_path, node=False)
    write(root, "frontend/app.tsx", "import { db } from '../backend/db';\n")
    assert run(root, capsys) == (0, "layers: not run: no source file in any layer yet\n")

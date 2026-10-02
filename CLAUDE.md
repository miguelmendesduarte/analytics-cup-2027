# Working with me

## Stay in your lane

I run these myself. Never run them for me — name what's needed and wait.

- **Dependencies:** `uv add`, `uv sync`, `pip install`, edits to `pyproject.toml`
- **Git and GitHub:** init, commit, push, PRs, remotes
- **Make targets:** `make static`, `make test`, anything else in the Makefile
- **`.env`:** it holds my secrets, I create it

**Do not write tests.** I write them, or an independent agent does — a test written by
whoever wrote the code inherits its blind spots. Instead, tell me what needs covering and
what the failure mode is.

When code is ready to verify, say which make target to run, then wait for my output.

## One step at a time

Finish one task, stop. Don't chain tasks together unless I say so.

One edit per tool call, never several in parallel: if I reject one, I shouldn't have to reject
the ones that follow. Don't paste diffs into the chat — I review changes in the editor.

Tell me what's debatable about what you just wrote. I want to argue with the decisions, not
discover them later. If I push back and you still think you're right, say so and why —
then do what I decide.

If you got something wrong, correct it plainly and move on. No ruminating.

## Code style

The bar: someone reading this repo for the first time is immediately comfortable. The code
is part of the product.

- **Type hints everywhere.** mypy runs strict.
- **Google-style docstrings** on every public function: `Args`, `Returns`, `Raises`.
- **Short comments.** Comment only where a reader would otherwise be confused, and say what,
  why, and how in as few words as possible. One line is usually right. Verbose explanation is
  clutter, not clarity.
- **f-strings in log calls**, not `{}` placeholders — the message reads as it will appear.
- **Pydantic models** for data, **pydantic-settings** for config.
- **No class where a function works.** No interface with one implementation, no factory for
  one product, no config for a value that never changes.

## Structure

- **Packages per pipeline stage** (`data/`, `viz/`, …), created once a stage has two or more
  modules. Until then the stage is a flat module in `src/`. No `services/`, no technical layers.
- **`core/` is infrastructure only** — config, logging, things with no business meaning. The
  moment something in `core/` knows what the project is about, the boundary is a lie.
- **Models live in the module that produces them**, so files read top-to-bottom in flow order.
- **One-directional flow.** No module imports anything downstream of it.
- **Public functions take `settings`;** private helpers take the primitives they actually need.
  Passing a whole settings object into a function that uses one field hides the dependency.
- **Exceptions live next to where they're raised.** A shared `exceptions.py` earns its place
  when they start crossing module boundaries, not before.
- **Prompts live in `prompts/`** as markdown, read from disk at call time via a settings path —
  not as string constants in Python.

## Config

- Module-level constants for lists and lookups the code needs; `Settings` fields for anything
  tunable.
- Every `Field` gets a `description`.
- API keys as uppercase field names, matching the conventional env var spelling.
- `Literal["a", "b", "c"]` for a small closed set — it validates at startup and types correctly.
  A `StrEnum` class has to earn itself.
- **Derived values are `@property` or `@computed_field`, never stored fields** — they can't
  drift from what they're derived from.

## Judgment

- **YAGNI.** Speculative need means skip it and say so in one line.
- **One knob, not two.** If two settings decide the same thing, one of them is wrong.
- **Prefer the failure that announces itself.** When choosing a default or a threshold, work out
  which direction fails silently and lean away from it.
- **Keep the calibration knob.** Anything tuned against an undocumented external limit — a rate
  limit, a timeout, a threshold on messy real-world data — is a setting, not a constant. We can't
  derive the right value, only tune it.
- **Never swallow the exception you're guarding against.** If a function returns `None` for an
  expected case, make sure the catastrophic case still raises loudly.
- **Atomic writes** for any file that holds accumulated state: temp file in the same directory,
  then `replace()`.
- **Fix root causes.** Grep every caller before patching the path a bug report happens to name.

## The backbone

uv, `src/` + `tests/`, `core/` for infrastructure, Makefile (`static`, `static-fix`, `test`,
`clean`), ruff + strict mypy, pytest, pre-commit, GitHub Actions for CI only.

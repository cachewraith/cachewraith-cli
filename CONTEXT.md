# CacheWraith Context

This document describes the current code flow in the repository as it exists today.

## 1. What This Project Is

CacheWraith is a Python terminal application with two overlapping execution models:

- A Textual-based TUI chat app built around `AgentManager` and agent classes in `cachewraith/agents/`.
- A CLI/provider abstraction built around `CommandRouter`, `ProviderDetector`, and provider classes in `cachewraith/providers/`.

In practice, the TUI and quick chat paths are the most complete user flows. The provider/router path exists, but some parts are currently not wired into the main prompt flow and some commands are broken at runtime.

## 2. High-Level Structure

- `cachewraith/main.py`
  Main Click entrypoint. Decides whether to show version, launch quick chat, launch the TUI, or run subcommands like `status`, `history`, `config`, and `providers`.
- `cachewraith/ui/`
  Textual UI: landing screen, agent selection, and chat screen.
- `cachewraith/agents/`
  Agent abstraction used by the TUI and quick chat. Current concrete agents are Gemini and Claude.
- `cachewraith/core/`
  Shared support code for config, history, provider detection, and provider routing.
- `cachewraith/providers/`
  CLI-mode provider abstraction intended for fallback/routing behavior.
- `install.sh`, `pyproject.toml`, `requirements.txt`, `Makefile`
  Packaging and installation helpers.

## 3. Startup And Entrypoints

### 3.1 Python/module entry

- `cachewraith/__main__.py` calls `cachewraith.main.main()`.
- `cachewraith/__init__.py` exposes `__version__`, `Config`, `get_config`, and `AgentManager`.

### 3.2 Installed CLI entry

`pyproject.toml` registers:

- `cachewraith-cli = "cachewraith.main:main"`
- `cw = "cachewraith.main:main"`

So both console scripts land in the same Click app.

### 3.3 Main CLI dispatch in `cachewraith/main.py`

`cli()` is a `click.group(invoke_without_command=True)` with:

- `--version` / `-v`
- `--agent` / `-a`
- `--quick` / `-q`

Execution branches:

1. `--version` prints `CacheWraith v<version>` and exits.
2. `--quick` or `--agent` calls `run_quick_chat(agent)`.
3. No subcommand:
   - prints the ASCII banner
   - loads config via `get_config()`
   - creates `AgentManager(config)`
   - checks `manager.get_available_agents()`
   - exits with a setup message if none are available
   - otherwise launches `CacheWraithApp().run()`

Additional subcommands are registered at the bottom:

- `status`
- `use`
- `ask`
- `history`
- `config`
- `providers`

## 4. Config And Persisted State

### 4.1 Config object

`cachewraith/core/config.py` defines:

- `AgentConfig`
- `UIConfig`
- `HistoryConfig`
- `Config`

`Config.__post_init__()` seeds default agent definitions if none exist:

- `gemini` enabled by default
- `claude` enabled by default
- `gpt` present but disabled

### 4.2 Config file locations

Using `platformdirs`:

- Config dir: `~/.config/cachewraith/`
- Config file: `~/.config/cachewraith/config.yaml`
- Data dir: `~/.local/share/cachewraith/`

### 4.3 Load/save flow

- `get_config()` returns a module-global singleton.
- `Config.load()` reads YAML if present, otherwise creates defaults and writes a config file.
- `Config.save()` serializes dataclasses back to YAML with `asdict(self)`.

### 4.4 Important current limitation

`Config.load()` converts `agents` and `ui` back into dataclasses, but it does not convert `history` back into `HistoryConfig`.

Current result:

- `config.ui` is a `UIConfig`
- `config.history` is a plain `dict`

That breaks code paths expecting `config.history.max_entries` or `config.history.ignore_patterns`.

## 5. Agent-Based Runtime Flow

This is the path currently used by:

- TUI mode
- quick chat mode
- direct `ask` command
- `status`
- `use`

### 5.1 Agent registry

`cachewraith/agents/__init__.py` registers:

- `gemini -> GeminiAgent`
- `claude -> ClaudeAgent`

There is no GPT agent implementation yet even though a `gpt` config entry exists.

### 5.2 Base agent behavior

`cachewraith/agents/base.py` provides:

- `AgentStatus`
- `Message` dataclass for chat history
- `AgentInfo`
- `BaseAgent`

`BaseAgent` responsibilities:

- check whether the CLI executable exists with `shutil.which`
- run subprocess commands with `execute_command(...)`
- optionally merge extra env vars from config
- report a version via `<cli> --version`

### 5.3 Concrete agents

#### Gemini

`GeminiAgent`:

- CLI command: `gemini`
- availability check: `gemini --version`
- send flow:
  - starts `subprocess.Popen`
  - builds command `[gemini, --model <model>, ...extra_args, <message>]`
  - streams stdout line-by-line
  - emits stderr as an inline error chunk if return code is non-zero

#### Claude

`ClaudeAgent`:

- CLI command: `claude`
- availability check: `claude --version`
- maps auth/rate-limit style errors to `AgentStatus`
- send flow is the same pattern as Gemini

### 5.4 Agent manager

`cachewraith/agents/manager.py` is the main state holder for the TUI path.

Initialization flow:

1. Store config.
2. Create `_agents` and `_current_agent`.
3. Call `_refresh_states()`.

`_refresh_states()`:

1. Iterates all registered agents.
2. Reads the matching `config.agents[name]`.
3. If enabled:
   - creates an instance
   - calls `instance.get_info()`
   - stores both info and instance
4. If disabled:
   - still builds an instance to obtain info
   - stores `instance=None`

Selection behavior:

- `get_available_agents()` refreshes and returns agents where `info.available` is `True`.
- `get_current_agent()` prefers:
  1. `_current_agent`
  2. `config.default_agent` if available
  3. the first available agent
- `set_current_agent(name)` updates `config.default_agent` and saves config.
- `auto_select()` prefers `gemini`, then `claude`, then the first available agent.

## 6. TUI Flow

The TUI is implemented in `cachewraith/ui/app.py`, `agent_selector.py`, and `chat_view.py`.

### 6.1 App boot

When `CacheWraithApp` is created:

1. It loads config with `get_config()`.
2. It creates `AgentManager(self.config)`.
3. It starts with `AgentSelector` mounted between `Header()` and `Footer()`.

### 6.2 Landing screen / agent selection

`AgentSelector` is the first visible screen.

Displayed elements:

- prompt input (`#landing-input`)
- list of agents (`#agent-list`)
- `Start Chat` button
- `Best Available` button

Selection flow:

1. It calls `agent_manager.get_all_agents()`.
2. It sorts agents so:
   - current agent first
   - available agents before unavailable
   - Gemini before Claude
3. It highlights the first available entry.
4. User can:
   - press Enter in the prompt box
   - select an agent in the list
   - click `Start Chat`
   - click `Best Available`

When an agent is confirmed, `AgentSelector` posts `AgentChosen(agent_name, initial_prompt)`.

### 6.3 App transition from selector to chat

`CacheWraithApp.on_agent_selector_agent_chosen(...)` handles that message:

1. Save `current_agent`.
2. Persist it via `agent_manager.set_current_agent(...)`.
3. Remove `#agent-selector`.
4. Mount `ChatView(agent_manager, agent_name, id="chat-view")`.
5. If the landing screen had a prompt, call `chat_view.submit_initial_prompt(...)`.
6. Otherwise focus the message input.

### 6.4 Chat screen composition

`ChatView.compose()` renders:

- a header showing the selected agent
- a scrollable message area
- one initial system welcome bubble
- an input box
- a send button
- a status bar

### 6.5 Sending a message in the TUI

`_send_message(content)` is the main TUI message flow:

1. Ignore empty input or concurrent generation.
2. Create a user `Message`.
3. Append it to `self.messages`.
4. Mount a `MessageBubble` for it.
5. Set `is_generating = True`.
6. Create an assistant `Message` placeholder.
7. Mount a `"Thinking..."` `Static`.
8. Start `self.run_worker(self._stream_response(...))`.

### 6.6 Streaming the assistant response

`_stream_response(prompt, message, placeholder)`:

1. Starts with `full_response = []`.
2. If `self.agent` exists, iterates:
   - `for chunk in self.agent.send_message(prompt, context=self.messages)`
3. For each chunk:
   - append to `full_response`
   - call `_update_response(...)` on the app thread
4. On errors, write an inline error string into the placeholder.
5. In `finally`:
   - set `is_generating = False`
   - set `message.content = "".join(full_response)`
   - append the finished assistant message to `self.messages`

Note: the UI updates the placeholder while streaming, but it does not replace that placeholder with a final `MessageBubble`. The conversation state is updated in memory, but the rendered message remains the streaming `Static` widget.

### 6.7 Switching agents in the TUI

Current primary switch path is app-level:

- `Ctrl+S` triggers `CacheWraithApp.action_switch_agent()`
- that calls `_do_switch_agent()`
- `_do_switch_agent()` removes `#chat-view`, remounts `#agent-selector`, and clears `current_agent`

There is also a `ChatView.SwitchAgent` message type, but the app-level binding is the practical path.

## 7. Quick Chat Flow

`run_quick_chat(agent_name=None)` is a plain terminal loop using `rich.console.Console`.

Flow:

1. Load config and create `AgentManager`.
2. Resolve the active agent:
   - requested agent if provided
   - otherwise `manager.get_current_agent()`
3. Exit if no available agent.
4. Get the agent instance and agent info.
5. Print a simple prompt loop.
6. Handle special commands:
   - `exit`, `quit`, `q`
   - `switch`
7. For normal input:
   - print assistant label
   - iterate `agent.send_message(user_input)`
   - print chunks directly

This path does not use providers, routing, fallback, or history persistence.

## 8. Direct `ask` Command Flow

`ask(prompt, agent, file)` also uses the agent abstraction, not the provider abstraction.

Flow:

1. Load config and `AgentManager`.
2. Resolve `agent_name = --agent or manager.get_current_agent()`.
3. Create/get the agent instance.
4. Print `Sending to <agent_name>...`.
5. Stream `agent_instance.send_message(prompt)` directly to stdout.

Important current behavior:

- `--file` is accepted by Click but never passed to the agent implementation.
- no history entry is written
- no auto-fallback is attempted
- `CommandRouter` is not used

## 9. CLI Subcommand Flows

### 9.1 `status`

Uses the agent path:

1. Load config.
2. Create `AgentManager`.
3. Call `manager.get_all_agents()`.
4. Render a Rich table showing availability and version.

This is currently one of the working command paths.

### 9.2 `use <agent_name>`

Uses the agent path:

1. Load config.
2. Create `AgentManager`.
3. Call `manager.set_current_agent(agent_name)`.
4. Persist the choice to config if successful.

### 9.3 `history`

Uses `HistoryManager`.

Flow:

1. Load config.
2. Create `HistoryManager(config)`.
3. Either:
   - `search(...)`, or
   - `get_entries(...)`
4. Render results in a Rich table.

Important current behavior:

- history data is stored in SQLite at `~/.local/share/cachewraith/history.db`
- prompt redaction depends on `config.history.ignore_patterns`
- because `config.history` currently loads as a plain dict, this command is at risk of failing in normal persisted-config scenarios
- no current chat/send path actually writes history entries, so the database may remain empty unless another caller uses `HistoryManager.add_entry(...)`

### 9.4 `config`

Flow:

1. Load config.
2. Render config file and data directory.
3. Render selected settings.

Current runtime issue:

- it tries to read `config.history.max_entries`
- but `config.history` currently loads as a dict
- this raises `'dict' object has no attribute 'max_entries'`

### 9.5 `providers list`

This is mostly static and currently works.

Flow:

1. Iterate `list_providers()`
2. Load each provider class
3. Render its display name, description, and install command

### 9.6 `providers info <provider>`

Intended flow:

1. Create `ProviderDetector()`
2. Call `detect_provider(provider)`
3. Render installed/version/status details

Current runtime issue:

- provider `check_status()` implementations call `self.execute_command(...)`
- `BaseProvider` does not define `execute_command(...)`
- command fails with errors like:
  - `'GeminiProvider' object has no attribute 'execute_command'`

## 10. Provider/Router Flow

This appears to be an intended CLI automation/fallback layer, but it is not the active path for `ask` or the TUI.

### 10.1 Provider registry

`cachewraith/providers/__init__.py` registers:

- `gemini`
- `claude`
- `aider`

### 10.2 Base provider behavior

`cachewraith/providers/base.py` defines:

- `ProviderStatus`
- `RateLimitInfo`
- `ExecutionResult`
- `BaseProvider`

`BaseProvider.execute(...)`:

1. calls `build_command(...)`
2. runs `subprocess.run(...)`
3. checks stdout/stderr for rate-limit patterns
4. returns an `ExecutionResult`

`BaseProvider.execute_streaming(...)` mirrors the agent streaming pattern with `Popen`.

### 10.3 Concrete providers

- `GeminiProvider` builds `[gemini, --model ..., --file ..., <prompt>]`
- `ClaudeProvider` builds `[claude, --model ..., --file ..., <prompt>]`
- `AiderProvider` builds `[aider, --model ..., --message <prompt>, ...files]`

### 10.4 Provider detector

`ProviderDetector` is supposed to:

1. iterate provider registry
2. instantiate each provider with config
3. call `check_status()`
4. cache provider info
5. answer “available providers” and “recommended provider”

This depends on provider status checks working, so today it is partially blocked by the missing `BaseProvider.execute_command(...)`.

### 10.5 Command router

`CommandRouter` is designed to:

1. resolve a provider from explicit input, config default, or `auto`
2. call `_try_execute(...)`
3. detect rate limiting from `ExecutionResult.rate_limit_info`
4. optionally try fallback providers via `_try_fallback(...)`

Important current reality:

- `CommandRouter` is imported in `main.py`
- but it is not used by `ask`, `run_quick_chat`, or the TUI
- so fallback logic is currently implemented in code but mostly not part of user-facing flow

## 11. History Storage Details

`cachewraith/core/history.py` stores history in SQLite.

Schema:

- `id`
- `timestamp`
- `provider`
- `prompt`
- `files`
- `success`
- `execution_time`

Behavior:

- prompts containing configured ignore patterns are replaced with `[REDACTED - sensitive content]`
- old rows are trimmed to `history.max_entries`
- `files` is stored as JSON text

Current gap:

- there is no active integration from TUI chat, quick chat, or `ask()` into `HistoryManager.add_entry(...)`

## 12. Packaging And Install Helpers

### 12.1 `pyproject.toml`

Declares:

- package metadata
- runtime dependencies
- optional dev dependencies
- console script entrypoints

### 12.2 `requirements.txt`

Lists the same main runtime dependencies in plain form.

### 12.3 `Makefile`

Provides convenience targets:

- `install`
- `dev`
- `test`
- `lint`
- `format`
- `clean`
- `build`
- `run`
- `check`

### 12.4 `install.sh`

This is a simplified installer/bootstrap script.

Important note:

- it does not install this exact repository as-is from source
- instead it creates a temporary minimal package with a simplified `main.py`
- that means the installer script currently describes a bootstrap/demo experience, not a faithful installation of the full repo code path

## 13. Current End-To-End Reality

If someone opens the repo today and runs the app in the local venv, the most accurate mental model is:

1. `main.py` starts everything.
2. Normal interactive usage goes through `AgentManager` and `cachewraith/agents/*`.
3. The Textual app begins in `AgentSelector`, then moves to `ChatView`.
4. Chat responses are streamed from agent CLI subprocesses.
5. Quick chat and `ask` also talk directly to agent classes.
6. The provider/router layer exists but is not the main prompt execution path.
7. Config and provider subcommands expose parts of the unfinished/partially broken provider-side architecture.

## 14. Confirmed Runtime Notes From This Workspace

Using `./venv/bin/python` in this workspace:

- `python -m cachewraith --version` works.
- `python -m cachewraith status` works.
- `python -m cachewraith providers list` works.
- `python -m cachewraith config` currently fails because `config.history` is a dict after load.
- `python -m cachewraith providers info gemini` currently fails because `BaseProvider` has no `execute_command(...)`.

Using the system `python` outside the repo venv currently fails earlier because dependencies like `yaml` are not installed there.

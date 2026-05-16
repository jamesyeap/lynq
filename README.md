# lynq

Automatically version-controls your Chrome bookmarks in a private GitHub repository. Every time Chrome saves your bookmarks, lynq detects the change and commits it.

## Requirements

- macOS or Windows
- Python 3.11+
- Google Chrome
- A GitHub account and [personal access token](https://github.com/settings/tokens) with `repo` scope

## Installation

Install [pipx](https://pipx.pypa.io) if you don't have it:

```bash
brew install pipx
pipx ensurepath
source ~/.zshrc   # or restart your terminal
```

Then install lynq:

```bash
git clone https://github.com/YOUR_USERNAME/lynq.git
cd lynq
make install
```

## Setup

Run the interactive setup wizard once:

```bash
lynq init
```

This will ask for your GitHub PAT, create a private repository, detect your Chrome profiles, and do an initial sync.

## Usage

| Command | Description |
|---|---|
| `lynq init` | Interactive setup wizard (run once) |
| `lynq sync` | Manually sync bookmarks right now |
| `lynq start` | Start the background daemon |
| `lynq stop` | Stop the daemon |
| `lynq restart` | Restart the daemon |
| `lynq status` | Show config and daemon state |
| `lynq install-service` | Auto-start at login (macOS only) |
| `lynq uninstall-service` | Remove auto-start (macOS only) |

## Auto-start on login (macOS)

```bash
lynq start
lynq install-service
```

The daemon will now start automatically every time you log in.

## How it works

lynq watches Chrome's `Bookmarks` file using the OS filesystem events API. When Chrome saves (it does so atomically via a rename), lynq waits 3 seconds for rapid successive saves to settle, then:

1. Reads all configured Chrome profiles
2. Writes each profile's bookmarks as a JSON file to a local git repo (`~/.lynq/repo/`)
3. Commits and pushes to your private GitHub repository

## Development

```bash
make install-dev   # editable install with test dependencies
make test          # run the test suite
```

# Gamer-Arcade

An arcade is a machine that plays games for Gamer and streams them to a player. This repository holds everything that runs on an arcade: the Linux image that plays the games, the agent that runs on the machine itself, and the pieces each host operating system needs to start that image.

The Gamer application (web app and backend) lives in `nyc-design/Gamer`. The backend tells an arcade what to do through the Arcade API, and this repository is the other end of that API.

Start with the [platform goal](docs/runtime-architecture.md). The user assigns work on the [shared Backlog.md board](https://github.com/nyc-design/Gamer-Arcade/tree/backlog/backlog/tasks). To start a chat, name the task and any reserved machine. For example: “Work on TASK-1. Use the workspace only until I confirm host access.” Follow the [task workflow](AGENTS.md), select checks in the [test matrix](docs/test-matrix.md) and reuse matching results from the [evidence log](docs/arcade-status.md).

**Prefer maintained upstream code.** Before adding or retaining a patch, check for a supported solution and read the [delivery standard](docs/delivery-standard.md#use-upstream-first). Record the independent test, player impact and removal condition. Keep one source for each change. The [ownership review](docs/arcade-status.md#upstream-reuse-and-patch-ownership-2026-12-18) distinguishes inherited patches from Gamer changes.

## What is here

| Folder | Contents |
|---|---|
| `image/` | The Gamer image: one Linux userspace (Hyprland, Punktfunk, patched Mesa, the shader layer and hook, rclone) built for x86-64 and arm64. Mac and Windows boot a VM. Linux currently requires an existing environment. See [image/README.md](image/README.md). |
| `docs/runtime-architecture.md` | The design of the arcade side. |
| `docs/research/` | Test records and measurements behind the design, the patches Gamer carries, and historical task notes. |
| `scripts/research/` | Test launchers and measurement scripts used on the Windows and Mac test machines. They are not the production host side. |
| `.github/workflows/` | Builds of the image and of its patched Mesa packages. |

The Arcade Agent is in `agent/`, the command procedures in `procedures/`, the contract with the backend in `contract/`, and the mocks and tests in `testing/`. [docs/arcade-status.md](docs/arcade-status.md) says what has been tested on which host.

## History

This repository was split out of `nyc-design/Gamer` on 2026-12-14. Pull request numbers and branch names in `docs/research/` (for example "PR 25", "PR 26" and `runtime/guest-image`) refer to that repository.

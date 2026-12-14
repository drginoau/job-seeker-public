# Claude 入口 / Claude entry

请先阅读 [README.md](README.md)，并按其安装与初始化步骤执行。
Please read [README.md](README.md), then follow its install and init steps.

依赖 / Dependencies: `python -m pip install -r Requirements.txt`（Mac 与 Windows 均可 / Mac and Windows）。

初始化对白见 `Guides/Init Script CN.md` 或 `Guides/Init Script EN.md`。第 0 步先用中英对照请用户选择语言，选定后只使用该语言说话，不要再中英并用。其他说明和模板为英文，由助手读后用用户的语言转述。
Init wording is in `Guides/Init Script CN.md` or `Guides/Init Script EN.md`. For step 0, greet the user in both languages and ask them to choose. After that, speak only that language. The other guides and templates are English; read them and explain in the user's language.

后续流程以 `README.md`、`Guides/Workflow Script CN.md`（或 `Workflow Script EN.md`）和 `Skills/` 下各技能的 `SKILL.md` 为准（`1 Manager`、`2 Radar`、`3 Writer`、`4 Apply`、`5 Outreach`）。能用代码完成的步骤跑 `Skills/*/Scripts/`，不要改用提示词。本产品须在 Mac 与 Windows 上同样可用：路径用 pathlib，不要调用特定操作系统的 shell 命令。
Later steps follow `README.md`, `Guides/Workflow Script CN.md` (or `Workflow Script EN.md`), and each skill's `SKILL.md`. When a step can be done in code, run `Skills/*/Scripts/`. This product must work the same way on Mac and Windows: use pathlib, and do not call OS-specific shell commands.

安装与 AI 客户端接入及更新指南见 `Installation and Update CN.md` / `Installation and Update EN.md`。
See `Installation and Update CN.md` / `Installation and Update EN.md` for installation, AI client setup, and update steps.

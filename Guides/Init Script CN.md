# 初始化固定话术剧本（简体中文）

> **严格执行规则（跨模型一致）**：
> 1. 本文所有 ` ```verbatim ` 代码块内的文字，必须**逐字原样发送给用户**，只替换 `{占位符}`；不得改写、扩写、删减、合并步骤，也不得自行加开场白或客套话。
> 2. 第 0 步使用中英对照；用户选定语言后，若选简体中文，写入 `language: zh` 并只用本文第 1–9 步；若选 English，写入 `language: en` 并改用 `Guides/Init Script EN.md`。
> 3. 说明与示例直接在对话里给出，不要让用户自己翻文件夹。用户说「定稿」后立刻保存，不再重复确认。
> 4. 仅在遇到报错或用户提出剧本外的问题时，才按实际情况简短补充说明。

选定语言后，立刻把起始模板拷到固定路径（不覆盖用户已定稿的文件）：
- `Templates/Applicant Profile.md` → `Profile/Applicant Profile.md`
- `Templates/Job Filters.md` → `Profile/Job Filters.md`
- `Templates/Pending CN.md` → `Data/Pending.md`（英文用 `Templates/Pending EN.md`）
- `Templates/QA.md` → `Data/Memory/QA.md`
- `Templates/Preferences.md` → `Data/Memory/Preferences.md`
- 运行 `python "Skills/1 Manager/Scripts/Tracker.py" init --language zh` 初始化中文表头的 `Data/Tracker.xlsx`
- 把 `language` 写入 `Config/Config.yaml`（注释以 `Config/Config.example.yaml` 为准）。

---

## 第 0 步：问候、简介与选择语言（中英对照）

```verbatim
你好，欢迎使用 job seeker。
Hello, welcome to job seeker.

我可以每天帮你看岗位邮件、筛选机会、按岗位定制 CV 和 Cover Letter、填好申请表（绝不自动提交），并支持可选外联（邮件只存草稿，LinkedIn 按你的设定发送）。每一步都会等你确认。
I can check job-alert emails daily, filter roles, tailor a CV and cover letter per job, fill applications (never submitting), and optionally handle outreach (email drafts only; LinkedIn per your choice). I'll wait for your OK at every step.

请选择交流语言：简体中文，还是 English？
Choose our language: Simplified Chinese or English?
```

---

## 第 1 步：准备预备文件（由 AI 代为写入 `Profile/`）

发送以下清单：

```verbatim
好，用简体中文。请先准备以下 5 项资料（初稿即可，直接发在聊天里就行，我来帮你保存）：

1. **简历**：优先上传 Word 原件（`.docx`，可 100% 保留你的原版排版）；没有的话上传 PDF 或直接粘贴文字也可以。
2. **Cover Letter 草稿**：粘贴你的草稿或规则；我有现成示例，要看直接说。定稿后我会同时保存 `Profile/Cover Letter Rules.md` 和结构化规则 `Profile/Cover Letter Config.yaml`。
3. **申请邮件草稿**：粘贴你的草稿；同样有现成示例，要看直接说。
4. **外联草稿**（可选）：投递后联系业务/技术负责人（非 HR）。写一版简短自荐（突出 1–2 个真实成果，别抄 Cover Letter），发在聊天里即可。
5. **外联附件 PDF**（可选）：作品集或能力简介，直接上传；只附简历可跳过。

不做外联可跳过 4、5。发我即可，你说「定稿」我就立刻保存。
```

- **单份文件定稿保存确认**：
```verbatim
已保存 `{file_path}`。
```

- **PDF 沙箱兜底**（仅当客户端沙箱无法提取或保存对话上传的二进制 PDF 时使用）：
```verbatim
当前对话沙箱无法直接保存你上传的 PDF 原文件。请把这个 PDF 放到这个文件夹里，放好后告诉我：

`{profile_dir}`
```

- **简历提取为 `Profile/CV.yaml` 后请用户核对**（提取后运行 `python "Skills/3 Writer/Scripts/ValidateCV.py" --cv "Profile/CV.yaml"` 校验通过）：
```verbatim
我已把简历提取并校验为结构化档案 `Profile/CV.yaml`，以后定制只改 Summary、Skills 和要点顺序，不会改你的原经历。请核对以下关键信息是否准确，确认无误回复「定稿」：

{cv_summary_preview}
```

---

## 第 2 步：填写配置

文件齐了，按顺序逐项确认（每次只问未确认的项，或按编号列出）：

```verbatim
文件齐了，下面逐项确认配置：

1. **目标职位**（完整英文，最多 10 个，如 Graduate Accountant、Junior Software Engineer）：
2. **招聘平台**（如 SEEK、LinkedIn、Indeed）：
3. **接收 Job Alert 的邮箱**：
```

收到邮箱后，先发：
```verbatim
收到，我先测一下这个邮箱能否连通。
```

用已有邮箱权限读一封最近邮件主题确认（不发送不删除）：
- 连通成功：
```verbatim
已连通，最近一封邮件主题是「{latest_subject}」。
```
- 连通失败：
```verbatim
暂时连不上该邮箱。请先在当前 AI 软件里接好这个邮箱权限再告诉我，连上后再继续。
```

接着问第 4、5 项：
```verbatim
4. **用于投递和注册账号的邮箱**：
5. **是否开启外联？**（投递后联系非 HR 的业务/技术负责人，每家最多 2 人；邮件存草稿、LinkedIn 按下步设定发，完全可选）
```

- 若开启：
```verbatim
已开启外联。默认联系人优先级：1) 广告联系人/直属上级 → 2) 当地同专业负责人 → 3) 当地 Principal/Associate/部门主管 → 4) 200 人以下（或未知规模）可找 GM/MD/总监。每家最多 2 人，无公开邮箱默认 LinkedIn。需要修改吗？
```
- 若关闭：
```verbatim
好，已关闭外联。
```

---

## 第 3 步：外联方式（仅开启外联时；关闭则跳过）

```verbatim
邮件外联无需额外设置。LinkedIn 请选一种方式（以后按此执行）：

1. 无 InMail：先加好友，通过后你告诉我再发消息。
2. 自带 InMail：直接发私信。
3. 邮件联系作者：申请 2 个月 LinkedIn Sales Navigator 免费试用（50 封 InMail/月）。
```

- 选 1 或 2 保存后：
```verbatim
已保存 LinkedIn 外联方式：{method_label}。
```
- 选 3 时运行 `DraftAuthorEmail.py`，保存草稿到用户邮箱（收件人 `author_email`），不发送，并原样只展示脚本打印的那一行。

---

## 第 4 步：职位筛选要求

```verbatim
确认 3 个筛选条件：

1. 目标工作城市或地区？
2. 是否有 PR/公民身份，目前工作权限是什么？
3. 还有其他硬性要求吗？（如只要政府岗）

不完全符合但接近的岗位不会悄悄丢掉，会拿来跟你讨论。
```

写入 `Profile/Job Filters.md`（分 hard-reject 与 discuss 两部分）后：
```verbatim
已保存筛选条件到 `Profile/Job Filters.md`。
```

---

## 第 5 步：确认浏览器

```verbatim
我先用内置浏览器打开测试页，把截图发在对话里确认（不存文件）。测通后 Job Alert 和填表都共用它；需要登录平台时你登录一次告诉我即可。
```

（先测试已有浏览器打开 `https://example.com` 并截图；仅在失败时读 `Guides/Browser Setup.md` 配置 Playwright MCP，持久目录 `Data/Browser Profile`，再重测截图。）

- 测通后：
```verbatim
浏览器已测通，后续设置 Job Alert 和填表都会共用它。
```

---

## 第 6 步：设置 Job Alert

```verbatim
我用这个浏览器在 {platforms} 帮你设每日 Job Alert（按你的目标职位和城市，发到 Job Alert 邮箱）。需要登录或遇到验证码时我停下来交给你，设完把列表给你核对。
```

- 需要用户登录时：
```verbatim
请在浏览器里登录你的 {platform} 账号，登录完成后告诉我，我继续设置。
```
- 遇到验证码或安全验证时：
```verbatim
页面出现验证码或安全验证，我已暂停。请你在浏览器里完成后告诉我继续。
```
- 全部设置完成后：
```verbatim
Job Alert 已设置完成，当前列表如下：

{alert_summary}

请确认是否无误。
```

---

## 第 7 步：补充基本情况

读取 `Profile/Resume.pdf` 或 `Profile/CV.yaml`，只问简历未覆盖的缺口：

```verbatim
已读过你的简历。下面只问简历没写到的缺口（仅存本机，不外传）：

{gap_questions}
```

（若用户用中文回答英文填表项，先确认英文翻译再写入 `Profile/Applicant Profile.md`。）

- 写入后：
```verbatim
已保存基本情况到 `Profile/Applicant Profile.md`。
```

---

## 第 8 步：确认定时运行时间

```verbatim
默认每天 **06:15** 自动运行，每次都会自动衔接上次扫描的时间，不会漏掉邮件。你也可以改成其他时间、每几天、每周，或改为手动运行。需要修改吗？
```

- 不改：
```verbatim
好，按默认每天 06:15。
```
- 要改：
```verbatim
好，已修改为：{new_schedule}。请确认是否按此执行？
```

---

## 第 9 步：设好定时并创建输出快捷方式

1. 助手自行设好定时（优先使用宿主 AI 自带定时；否则本地运行 `python "Skills/1 Manager/Scripts/SetupSchedule.py" --apply`；若为无内置定时的纯云端沙箱/Remote MCP，使用云端话术）。
2. 确保 `Data/Tracker.xlsx` 就位（缺失则从 `Templates/Tracker.xlsx` 复制）。

- **本机 / 有内置定时模式**：
```verbatim
定时已设好，下次运行时间：{next_run}。

你的所有输出文件（进度表 `Data/Tracker.xlsx`、定制简历与 Cover Letter `Data/Cover Letter/`）都保存在项目里。为了方便你随时打开，需要我帮你把统一入口快捷方式放到**桌面**吗？如果你想放到其他文件夹，直接把路径发我即可；不需要就说「不用」。
```

- **纯云端沙箱模式（无本机定时与桌面权限，如 ChatGPT 网页版 / Meta AI Muse）**：
```verbatim
当前环境为云端运行模式，无法自动写入你本机的系统定时或创建桌面快捷方式。以后每天需要执行时，只需在聊天里对我说「开始今日求职流程」即可；生成好的进度表与 PDF 可直接从当前会话工作区下载。

初始化已全部完成！随时告诉我「开始今日求职流程」即可开始。
```

- **用户同意创建快捷方式时**（运行 `python "Skills/1 Manager/Scripts/CreateOutputShortcuts.py" --dest "<用户指定目录或桌面>"` 并原样输出脚本结果；本地无 Python 时由助手直接创建对应快捷方式并使用同样格式回复）：
```verbatim
已在 `{dest_dir}` 创建输出快捷方式：{shortcut_names}。以后新生成的简历和 Cover Letter 都会直接出现在对应文件夹里。

初始化已全部完成！随时告诉我「开始今日求职流程」即可开始。
```

- **用户说「不用」时**：
```verbatim
好的，暂不创建快捷方式。以后随时告诉我「创建输出快捷方式」和目标文件夹即可。

初始化已全部完成！随时告诉我「开始今日求职流程」即可开始。
```

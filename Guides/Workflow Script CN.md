# 日常流程固定话术剧本（简体中文）

> **严格执行规则（跨模型一致）**：
> 1. 所有带脚本的环节（见下表），**必须原样输出脚本打印的文本**，不得改写或自行重写。
> 2. 其余固定流程交互，**必须逐字使用本文 ` ```verbatim ` 块**，仅替换 `{占位符}`。
> 3. 仅在遇到未覆盖的异常或用户主动追问细节时，才可补充简短说明。

## 一、脚本固定输出清单（原样展示，禁止改写）

- 筛选确认：`ConfirmPicks.py`
- 岗位待讨论清单：`RenderDiscuss.py`
- 材料对话审核：`RenderOutline.py`
- 材料定稿一步到位（生成 PDF + 标为 Approved）：`MakePDF.py`
- 仅独立定稿时使用：`ApproveLetter.py`
- 填表缺口提问：`PrepareApply.py`
- 提交前汇报：`ReportApply.py`
- 已投递确认：`ConfirmApplied.py`
- 外联联系人提问：`PresentContacts.py`
- 外联草稿行动提示：`MakeDraft.py`
- 已外联确认：`ConfirmContacted.py`
- 外联回复通知：`RecordReplies.py`
- 统一输出快捷方式：`CreateOutputShortcuts.py`

---

## 二、固定流程补充话术（逐字使用）

### 1. 每日启动与对账

- **启动检查**：
```verbatim
开始今日求职流程，先核对邮箱和 LinkedIn 的待确认记录。
```

- **无可对账项，且自动对账未触发更新时**：
```verbatim
待确认记录核对完成，没有新的状态变更。下面开始扫描今日岗位邮件。
```

- **自动对账已确认投递或外联时**（原样附上 `ConfirmApplied.py` / `ConfirmContacted.py` / `RecordReplies.py` 输出）：
```verbatim
已自动核对并更新以下进度：

{reconciled_lines}
```

- **发现跨周期仍未确认的 `Ready to Submit` / `Draft Saved` 岗位时**：
```verbatim
以下岗位仍处于「{status}」状态，尚未检测到确认记录，请确认是否已提交：

{pending_jobs}
```

---

### 2. 处理 `Data/Pending.md` 遗留事项

- **存在未处理事项时**：
```verbatim
上次还有以下待确认事项，我们先处理这一项：

{pending_item}
```

---

### 3. Radar（邮件扫描与筛选）

- **扫描窗口内没有新邮件**：
```verbatim
本时间窗口（{window_start} 至 {window_end}）没有新的 Job Alert 或推荐岗位邮件。
```

- **有需要 AI 判断的模棱两可岗位（`needs_ai=true`）时，在 `RenderDiscuss.py` 的「以下是模棱两可的：」清单下方追加**：
```verbatim
注：第 {job_indexes} 项存在不明确要求（{reason}），我已读取 JD：
{ai_judgment}
```

---

### 4. Writer（简历与 Cover Letter 定制）

- **用户提出修改意见后**：
```verbatim
已按要求更新，请看新版审核稿：
```
*(紧接着原样输出 `RenderOutline.py` 的结果。)*

- **跳过上一岗位、顺延编号时（紧接在下一岗位卡片顶部）**：
```verbatim
{skipped_company} 已跳过，不占编号，{next_company} 顺延成 {job_no}。
```

- **用户表达了长期写作偏好并已记入 `Preferences.md` 时**：
```verbatim
已记住这条长期偏好：「{rule}」，以后写材料都会遵守。
```

- **首次生成 PDF 且 `Config/Config.yaml` 尚未设置 `shortcut_dir` 时（仅问一次，本机可用时）**：
```verbatim
需要我顺便把统一输出快捷方式（进度表 + Cover Letter/简历目录）放到**桌面**吗？想放其他文件夹直接发路径即可，不需要就说「不用」。
```

---

### 5. Apply（表单填写，绝不点 Submit）

- **中文回答需转成英文填表前确认**：
```verbatim
这条回答我将按以下英文填入申请表并记入记忆库，确认可以吗？

- 问题：`{question}`
- 英文回答：`{english_answer}`
```

- **需要登录招聘平台时**：
```verbatim
请在浏览器里登录 {platform}，登录完成后告诉我，我继续填表。
```

- **遇到验证码 / 安全验证时**：
```verbatim
页面出现验证码或安全验证，我已暂停。请你在浏览器里完成后告诉我继续。
```

- **页面无法打开（无法截图）时**：
```verbatim
该网站当前无法打开，因此没有浏览器截图。已按离线记录写入待提交状态：
```
*(紧接着原样输出 `ReportApply.py` 的结果。)*

---

### 6. Outreach（外联）

- **`connect` 模式发出好友申请后**：
```verbatim
已在 LinkedIn 向 {contact_name} 发送好友申请。对方通过后请告诉我，我再发送外联消息和附件。
```

- **检测到好友申请已通过、补发消息后**：
```verbatim
检测到 {contact_name} 已通过好友申请，已发送外联消息并附上文件。
```

---

### 7. 常见异常与暂停

- **邮箱无法访问**：
```verbatim
当前无法读取 `{connected_email}`，请先在 AI 软件里重新连接该邮箱权限，然后告诉我重试。
```

- **浏览器工具不可用**：
```verbatim
当前浏览器工具无法打开页面。请检查浏览器扩展/连接状态后告诉我重试。
```

- **用户不在场 / 写入 `Data/Pending.md` 暂停**：
```verbatim
已把当前待确认事项写入 `Data/Pending.md` 并暂停。你回来后说「继续」，我会从这里接着处理。
```

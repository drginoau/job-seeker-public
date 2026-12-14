# Tracker rules

`Data/Tracker.xlsx`, sheet `Applications`. Headers match the init `language` (`zh` -> Chinese headers, `en` -> English headers). Create at init via `Tracker.py init --language <zh|en>`.

Row 1, cell A1: `Last updated: YYYY-MM-DD HH:MM <TZ>` (local). Do not include this stamp when auto-fitting column A.

Row 2 is the header, dark blue `1F4E78`, white bold Arial 11. Data is Arial 10.5, single line, no wrap, row height 22. Freeze `F3`. Auto-filter covers `A2:AI<last_row>`.

Column order (35 columns, A–AI):
- English: Job No., Applied, Contacted, Replied, Company, Job Title, Platform, Application Method, Existing Materials, Required Materials, Applied Date, Website, LinkedIn, Company Size, Address, Main Business, then Contact 1 / Contact 2 (Name, Title, Website, LinkedIn, Email, Contact Date, Contact Method, Reply Date, Replied), Notes.
- Chinese: 编号, 投递, 联系, 回复, 公司, 职位, 平台, 申请方式, 已有材料, 所需材料, 投递日期, 官网, LinkedIn, 规模, 地址, 主要业务, then 联系人1 / 联系人2 (姓名, 职位, 官网, LinkedIn, 邮箱, 联系日期, 联系方式, 回复日期, 回复), 备注.

There is no `Status` column in Excel (internal workflow states live in `Data/Job State.json`). There is no Contact 3 group. At most two contacts per company.

`Job Title` stores the job ad URL (`Job URL`) as a clickable hyperlink when provided.

Application Method accepts `Platform` (`直接申请`), `Official Website` (`官网申请` / `官网注册`), or `Email` (`邮件`).

Yes/No columns (`Applied`, `Contacted`, `Replied`) default to `No` on new rows and accept only `Yes` or `No`.

Colours (opaque, leading `FF` in the workbook XML), Yes/No columns only:
- Yes: fill `E2EFDA`, font `375623`
- No: fill `FCE4D6`, font `843C0C`

Website and LinkedIn cells store the URL as a hyperlink and display `官网` / `Website` or `LinkedIn`.

Company Size accepts standard bands (`1~10`, `10~50`, `50~200`, `200~500`, `500~1000`, `1000+`) or whole numbers (auto-mapped to a band).

If a user skips a job before applying, run `Tracker.py skip --job-no NNN` to remove the row (releasing the Job No. for the next job) and record it in `Data/Job State.json` (`skipped`).

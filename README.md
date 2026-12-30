# mcm-lit 美赛建模与文献检索插件（v0.2）

纯技能型插件（`SKILL.md` + 本地 Python 标准库脚本，**不依赖任何 MCP 服务**），跨平台支持 **Kimi Work**、**DeepSeek Harness（dsh）** 与 Claude 系环境，专门检索我们美赛资料库 `mcm-2027` 的论文索引和数据目录，并辅助建模训练与论文写作。

## 一句话使用示例

- 查论文：**「查论文 微分方程」** 或 **`/mcm-lit 遗传算法`**
- 找数据：**「找数据 各省GDP 人口」** 或 **`/mcm-lit 找数据 碳排放`**
- 全链路建模写草稿：**「用 mcm-lit 建模写论文：基于本地碳排放数据做预测建模并写模型章节草稿」**

## 队友只需收藏这一个链接

- **插件仓库（本仓库）**：<https://github.com/Absurdity15/mcm-lit-plugin>
- **数据仓库 mcm-2027（索引与数据目录所在）**：<https://github.com/Absurdity15/mcm-2027>
  - 注意：数据仓库是**公开只读仓库（Public）**——队友**无需 GitHub 账号、无需邀请权限**就能直接克隆或下载 ZIP，只有维护者本人能推送修改。
  - 首次使用前把数据仓库克隆到本机任意目录（无需登录）：`git clone https://github.com/Absurdity15/mcm-2027.git`
  - 自 v0.2 起，仓库里新增了 **`data_catalog/`**（只含元数据的 CSV 数据目录）：即使队友只 clone 了 git 仓库、本机没有 `papers/` 文件夹，也能直接查到 7,872 个本地工作副本数据表（含列名预览）以及约 4.4 万个压缩包内 `.xls/.dta/.sav` 年鉴数据的“来源压缩包 + 包内路径”位置，再按网盘定点下载单个文件。
  - 论文与数据本体不在 git 里：按检索结果给出的“来源压缩包 + 包内路径”，到下面的网盘分享**定点下载**对应文件即可。
- **网盘原始分享（论文与数据包出处）**：<https://pan.baidu.com/s/1rVzpX7-6rR7IHIw3dmryJQ?pwd=2027>　提取码：**`2027`**

---

## 各平台安装说明

### 1. Kimi Work

**方式 A：个人市场安装（本机维护者已登记并安装）**
维护者本机「插件」页 →「个人」页签可直接安装/更新 `mcm-lit`。

**方式 B：导入仓库链接安装（推荐给队友，跨机器通用）**
1. 在 Kimi Work「插件」页的个人市场 / Plugin Builder 导入入口，选择**“导入仓库链接”**，粘贴：
   `https://github.com/Absurdity15/mcm-lit-plugin`
2. 识别为纯技能型插件 `mcm-lit` 后确认安装/更新（无需配置 MCP）。若插件 Builder 提示转换生成新版 `skills/` 目录结构，确认安装即可，脚本与参考资料都在包内。
3. 触发：直接说“查论文 / 找数据 / 建模写论文 …”，或输入 `/mcm-lit <关键词>`（若界面把插件技能显示为 `mcm-lit:mcm-lit` 等命名空间形式，点技能面板里的 `mcm-lit` 即可）。

### 2. DeepSeek Harness（dsh）

dsh 的技能目录规范可能随版本变化，**这里给出保守方案**：

1. 下载或 clone 本仓库后，把整个文件夹重命名为 **`mcm-lit`**（确保文件夹内直接是 `mcm-lit/SKILL.md`、`mcm-lit/scripts/`、`mcm-lit/references/`，不要多套一层嵌套目录）。
2. **整个 `mcm-lit` 文件夹放入 dsh 的技能目录**（**必须连同 `scripts/` 和 `references/` 一起放**，只复制单个 `SKILL.md` 会失去脚本检索和建模写作细则能力），然后重开 dsh 会话或重载技能。
3. **目录路径以 dsh 文档为准**（常见为 dsh 配置的 skills 目录或 `~/.claude/skills/` 一类路径，请以你安装的 dsh 版本官方文档说明为准）。
4. 本包同时带有 `.claude-plugin/plugin.json`：如果你的 dsh 版本支持按 Claude 系插件清单识别插件目录，也可直接把整个 `mcm-lit` 目录作为插件加载；遇到识别差异统一回到上面的保守方案。
5. dsh 中 agent 需要能执行 Python（运行 `python` 或 `python3` 本机脚本，脚本核心只用标准库）。触发方式：`/mcm-lit <关键词>` 或自然语言 **“查论文… / 找数据… / 用 mcm-lit 建模…”**。

### 3. Claude Code / Claude 系环境

- 把整个目录命名为 `mcm-lit` 放入技能目录（如 `~/.claude/skills/mcm-lit/`），或作为含 `.claude-plugin/plugin.json` 的插件目录加载。同样保留 `scripts/` 与 `references/` 子目录完整。

---

## 首次配置与自动化规则

- **首次使用**：读取用户主目录 `.mcm-lit/config.json` 的 `repo_path`。未配置时会**询问你本机 `mcm-2027` 克隆路径**并校验后记住（首次建索引约 1 秒，缓存存于 `.mcm-lit/cache/`）。若你在本机有原始资料压缩包目录，也可在确认后配置 `source_root` 启用按需单文件抽取。
- **查论文**：按题型/方法选 2~3 篇，展示标题、年份、题型、核心方法、亮点、来源压缩包、包内路径和三类可用点（模型结构/数据处理/图表，注明来源）。本机有原文时**先征得你同意**才精读摘要/假设/方法（单次最多 3 篇、只读相关章节）；在网盘则给定点下载指引。
- **找数据**：优先返回本地可读 CSV/XLSX（列名预览 + 只读抽样预检），也能查到压缩包内未落地的 `.xls` 年鉴数据位置；不自动下载网盘大文件；本地包内抽取单文件需明确同意。
- **建模与论文写作（v0.2 新增）**：在项目目录落盘 `project_state.json`、`results/metrics.json`、`figures/`、`paper/citations.json`；论文指标必须来自真实运行结果，写作遵循 COMAP 2027 规则（整份提交 **25 页总页数上限**、AI 使用披露），支持自动编译（本机有 TeX 时）与 `check-project` 自检。
- **长期记忆**：结论连同出处写入平台记忆（若有）与 `.mcm-lit/memory.md`，同类问题优先复用。

## 目录结构与清单一致性

```text
mcm-lit/
├── SKILL.md                        # 核心规则与模式路由（跨平台，无写死绝对路径）
├── kimi.plugin.json                # Kimi 平台清单（版本 0.2.1，根 SKILL.md 入口）
├── .claude-plugin/plugin.json      # Claude / dsh 系平台清单（版本 0.2.1）
├── README.md                       # 本文件（单入口说明）
├── scripts/
│   └── mcm_store.py                # 纯标准库本地检索/数据抽样/按需抽取/项目自检脚本
└── references/
    ├── modeling_workflow.md        # 建模与模型训练工作流细则
    └── paper_workflow.md           # MCM/ICM 论文写作与 2027 合规检查细则
```

- `SKILL.md` frontmatter、`kimi.plugin.json`、`.claude-plugin/plugin.json` 三处的 `name`（`mcm-lit`）、`description` 完全一致，版本一致（`0.2.1`），入口统一为根目录 `SKILL.md`。
- `mcm_store.py` 核心仅用 Python 标准库；`openpyxl / pandas / xlrd / pypdf` 等仅在本机已安装时选用，脚本本身不联网下载、不安装软件、不上传数据。

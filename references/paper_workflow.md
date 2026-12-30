# MCM/ICM 论文写作与合规检查工作流细则（供 SKILL.md 引用）

本细则供 agent 在用户要求“写论文 / 写建模报告 / 按模板排版”时使用。**只写基于真实运行结果和已核实文献的内容，严禁编造实验数值、参考文献或图表。**

## 1. 官方规则锚点（2027 MCM/ICM）

- **25 页总页数上限（2027 官方口径）**：2027 官方规则明确 **25 page limit applies to the entire submission**，包含 Summary Sheet、Solution、Reference List、Table of Contents、Notes、Appendices、Code 以及赛题特定要求等全部组成。排版与检查一律按“整份 PDF ≤ 25 页”控制，不要把附录和代码无节制塞满导致超限。正式提交前请以当年官方 `instructions.html` 最新原文再核对一次 AI 使用报告是否计入总页数及放置位置。
- **AI 使用披露**：COMAP 允许负责任地使用 LLM/AI 工具，但要求透明诚实：
  - 正文中对 AI 实质参与的内容做行内引用（in-line citations）并在 References 中列出所用工具与模型名称、版本/日期及用途；
  - 按官方《Use of AI Tools / Contest AI Policy》要求附 **Report on Use of AI**（列出工具名/型号、用途环节、输入提示词概述与人工核验说明）；
  - 所有 AI 生成内容、引用和数据结论必须由团队核实准确性（插件在 `paper/citations.json` 与 `project_state.json` 的 `ai_usage_log` 中自动记录草稿痕迹，写作过程中每次调用 AI 辅助生成段落或代码时及时把用途记入 `ai_usage_log`，方便最后汇总 AI 报告，绝不隐瞒）。
- **图表与引用合规**：所有图表若非本队原创必须标注具体来源；引用文献作者/题名/年份/期刊拿不准的字段不要编——标 `verified: false` 并在草稿检查中暴露出来让用户核对。
- **网络与讨论限制**：比赛期间不得向队外人员/公开论坛泄露赛题或讨论解题；本资料库的索引仓库已改为公开只读以便分发；但比赛期间仍严禁向队外泄露赛题或公开讨论解题细节，尤其**不要把正在撰写的队伍比赛论文草稿上传到任何公开 GitHub 仓库**（只在本地项目目录或私有渠道协作）。

## 2. 模板选择（从资料库 templates/ 取，不写死本机路径）

设 `<repo>` 为用户配置的 `mcm-2027` 本地仓库路径（从 `~/.mcm-lit/config.json` 读取或参数 `--repo`）。常用模板：
- **LaTeX（美赛标准推荐）**：`<repo>/templates/` 下含 `mcmthesis.cls` 的模板目录（以及 `模板与思路清单.md` 中列出的美赛 LaTeX 模板路径，可先从 `模板与思路清单.md` 的模板表查找精确路径）。将整个模板目录复制到 `<PROJECT_DIR>/paper/` 下再写正文，保持 `.cls/.sty/.bib` 与主 `.tex` 同级。
- **Word**：`<repo>/templates/2020美赛Word论文模板/` 或 `模板与思路清单.md` 中列出的美赛 Word 模板。有 `python-docx` 时用其填充段落与图片；没有 `python-docx` 时用 Markdown 写完整稿并说明可用 Word 打开套用样式（不要手工破坏 `.docx` zip 结构）。

编译与排版工具链探测（只检查不安装）：
- `shutil.which('xelatex')` / `pdflatex` / `latexmk` 存在时：在 `<PROJECT_DIR>/paper/` 运行编译（优先 `xelatex` 或按模板说明 `pdflatex`，中文模板按模板要求选编译器），捕获日志修复明显语法错误（最多自动修 2 轮），输出 PDF 路径。
- 本机无 LaTeX：直接交付 `.tex` 源文件（或 `.md` / `.docx` 草稿）并明确提示“未编译 PDF，需在有 TeX 环境的机器编译核页数”。

## 3. 正文结构（按美赛评卷习惯）

1. **Summary Sheet（摘要页）**：最后写但最打磨——分别对应问题 1/2/3 的任务、所用模型、关键真实数值结果（从 `results/metrics.json` 摘，带单位）、灵敏度/稳健性结论、主要创新点。摘要独立成页。
2. **Problem Restatement & Background**：背景简述 + 按子问题拆解任务 + 相关文献工作（引用检索到且可核实的论文）。
3. **Assumptions & Justifications**：4~8 条关键假设，每条给出建模理由与合理性边界；记录进 `project_state.json` 的 `assumptions`。
4. **Notation**：符号表（与代码变量/公式符号一致）。
5. **Model 1..k（模型建立与求解）**：每个模型写清“目标/输入输出 → 核心假设与方程 → 参数估计或求解算法流程 → 实现细节（可引用 `code/` 脚本名）”。参考库内论文的方法结构时用“借鉴并改进了…（cite）”的方式引用，不照抄段落。
6. **Results & Validation**：表格与图（`figures/` 下真实生成的 PNG/PDF）配合，**所有数字必须与 `results/metrics.json` 一致**，写清单位与误差含义；包含基线对比和消融/对比实验结论。
7. **Sensitivity & Robustness Analysis**：用真实跑出的灵敏度数据说明模型稳定性与适用边界。
8. **Strengths & Weaknesses / Conclusions**：优点具体、缺点诚实（如外推性、数据粒度限制），结论回扣问题目标与政策建议（若题目要求）。
9. **References**：只列 `paper/citations.json` 中的文献；`verified: true` 表示作者/题名/年份/出处已核对（可来自原文首页经用户确认后的阅读，或可靠检索元数据）。拿不全期刊卷期页的标 `verified: false` 交由用户补，不编造页码。可附 BibTeX（用本地已装 `bibtex`/`biber` 时自动编译）或手工格式化。
10. **Report on Use of AI + Appendices**：从 `project_state.json` 的 `ai_usage_log` 汇总生成 AI 使用报告；附录只放核心补充表与必要代码说明，严格监控 25 页总页数。

## 4. 文献与数据源出处登记格式（`paper/citations.json`）

每条 reference 字段：
`{"key": "ref1", "title": "...", "authors": "已核实或[待核对]", "year": "...", "venue": "已核实期刊/会议或[待核对]", "verified": false, "source_archive": "index.md来源压缩包", "inner_path": "包内路径", "local_rel": "解压后路径", "note": "借鉴了哪个模型/图表思路"}`
- 未经核实完整出版信息的条目 `verified` 必须为 `false`；只有作者、题名、年份/来源都核对过才置 `true`。
- 数据集来源也记录进 `project_state.json` 的 `data_sources`（文件名、本地路径或包内路径、下载/处理日期、单位与口径说明），论文“数据来源”段落写清真实出处（如国家统计局/某年鉴，按数据表内说明核实，不要猜出处机构）。

## 5. 交稿前自动检查

运行：
`python <SCRIPT> check-project --project-dir <PROJECT_DIR>`（有 PDF 可加 `--pdf <路径>` 或放入 `paper/` 根目录自动检测）

脚本返回 `ok: true/false` 与 `errors` / `warnings`：
- 占位符残留（`TODO`、`待核对`、`待补` 等）会判为 `errors`，提交前必须清零（或把确需人工补的项明确汇总给用户）。
- 引用不存在的图片文件会判为 `errors`。
- PDF 页数超过 25 页判为 `errors`（若本机有 `pypdf` 能统计页数）。
- 处理完所有能自动修的 errors 后，把剩余 `warnings` 和“必须人工核对的事项”（如参考文献出版字段、AI 报告格式、页数与当年官方提交入口要求）列成简短清单交给用户。

## 6. 全自动化模式 vs 正式比赛模式

- 用户在 Auto/自动模式下要求“一键跑到底”时：可以连续执行查文献→查数据→inspect→训练→灵敏度→写草稿→`check-project` 自检，不必每一步都停下来等回复；但以下情况**仍然停下询问**：① 需要从网盘下载大文件或从本地包抽取单文件前未获同意（`extract-one` 不加 `--confirm` 会拒绝）；② 需要读本地论文原文正文前未获同意；③ 数据/环境硬性缺失且无替代方案；④ 用户要求不可违背的原生规则限制。
- 正式比赛时强烈建议在摘要定稿与提交前由三人队人工通读一遍，核查模型逻辑、引用真实性、AI 披露和 25 页限制。

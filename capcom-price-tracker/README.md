# Steam 美国区促销追踪

本目录追踪经核验的 Steam 美国区游戏购买包：
`catalog.csv` 为 CAPCOM，`catalog_bandai.csv` 为 BANDAI NAMCO，
`catalog_konami.csv` 为 KONAMI，`catalog_koei_tecmo.csv` 为 KOEI TECMO，
`catalog_sega.csv` 为 SEGA，`catalog_square_enix.csv` 为 SQUARE ENIX；
第一批接入 Paradox Interactive 和 Valve；第二批接入 Focus Entertainment、2K、Rockstar Games 和 Warner Bros. Games；第三批接入 Electronic Arts、Ubisoft、Activision 和 KRAFTON。第四批接入 Bethesda Softworks、Xbox Game Studios 和 PlayStation Publishing LLC。当前启用的发行商见 `publisher_config.py`。
每次运行分别请求 Steam 商店的
`packagedetails?packageids=...&cc=us&l=english`，记录**当时观察到的**美元原价、现价、折扣。
不使用 Steam Web API Key。该商店接口没有公开的长期可用性承诺。

## 口径

- 2026-11-06 首次核对后有 73 款付费游戏，2026-11-12 补入 6 款后当前为 79 款。另有免费/工具/试玩、日本区 Z 版本和美国区不可购条目不计入分母，详见排除表及 `capcom_scope_review_20261112.csv`。
- Revelations 2 固定为 Deluxe Edition，Package ID `84647`；DMC5 固定为通常销售的 + Vergil，Package ID `613144`。新增 Resident Evil 5 当前可购 Gold Edition（`62118`）、Resident Evil 6 当前可购 Complete（`50980`）为明确标注的版本例外。
- 不根据 App 页面的 `price_overview` 猜版本，直接请求固定购买包，且核验其包含目标 AppID。
- 单款购买包请求或价格失败时，其他游戏的有效采样照常保存，失败项及预期清单写入 `data/collection_status/`。当日仍有应采游戏缺少有效观察时，发行商参与率及促销数留空，监测数保留应采数量，不把缺失当成 0 或缩小分母。部分失败以 Actions warning 提醒；全数失败仍报错并保存缺失记录。新作候选核验失败时单独记录。
- 每天采价两次：09:17、21:17 日本时间（cron 为 00:17、12:17 UTC）。早间运行同时查新，手动运行也会查新。GitHub 的实际启动可能延迟。
- 遇到 Steam HTTP 429 时，同一发行商的采集线程共同暂停，优先采用 Retry-After。累计等待预算为 120 秒，超出预算则停止本轮后续请求并保留缺价记录。
- **不补齐采样间隔，不声称知道折扣的准确开始/结束时间。** 每天热力图代表这一天任一成功采样发现促销；最大折扣为当天观测到的最大值。

## 购买包变更与历史缺价回填（2026-12-28）

### 购买包失效后怎样处理

早晚采价都检查旧包。Steam 明确返回旧包失效、无有效标价或不再包含目标本体时，采集器核对同一 AppID 的美国区购买选项。早间复用本轮可购检查，其他轮次只为异常游戏补查。网络错误、限流和临时服务故障不会触发换包。

只有同时满足以下条件才会换包并保存本轮的新价格。

- 原购买包已从美区商店选项中消失。游戏的 AppID、发行商和付费本体身份通过核验。
- 新包是唯一匹配原版本的选项。预购、早购特典和标准版本体可衔接。若商店本体已更名为同名 Legacy Edition，仅在它是唯一销售包时允许从 Base 衔接，并明确记录版本。不会因仅剩豪华版就自动切换。
- 新包号未被同一清单中其他条目占用，包名与版本吻合，内容只含该本体及商店明确关联的 DLC。商店选项、美元价格概览和新包的实付价一致，概览与新包的正价和折扣也一致，实采时间在同一日本日期内。

每轮保留旧包响应和核验依据。核验结果写入 `data/collection_status/<run_id>.json` 的 `package_checks`，通过后更新对应 catalog 行及 `tracking_note`，下一轮直接采新包。同一发行商单轮触发复核的数量超过 2 款且超过清单的 10% 时暂停批量换包。无法确认时在 Actions 中告警，旧清单保留，缺价沿用原规则。实际停售仍由原有跨日核验处理。

### 54 个厂商日的范围与来源

| 厂商 | AppID | 日本日期（含首尾） | 天数 | 美区本体价格 | 折扣 |
|---|---|---|---:|---:|---:|
| Ubisoft | 4084710 | 2026-12-05 至 12-26 | 22 | $39.99 | 0% |
| KOEI TECMO | 2916700 | 2026-12-10 至 12-26 | 17 | $69.99 | 0% |
| 2K | 8870 | 2026-12-12 至 12-26 | 15 | $7.00 | 65% |

[审核记录](data/history/reviewed_gaps.json) 保存每段依据和来源。[逐日重建明细](data/powerbi/reconstructed_days.csv) 可按 `date_jst + publisher + appid` 与逐款表关联。其中《进击的巨人3》12 月 10 日按发售期价格及历史最低价推定，单列为 `launch_day_inference`。其余 53 天按公开价格史复算。《生化奇兵：无限》按 Legacy Edition 正价 $19.99 计算，12 月 12 日当天已有折扣。

重建仅作用于采集清单已列为缺失的游戏日，原始快照、原始响应和 115 份失败记录都保留。若后续找到真实快照，采样优先。逐款表中重建行的 `sample_count` 为 0，历史包号和实际观察时刻留空。覆盖表按可用于日统计的游戏数计数，发行商分母不变，仍有其他缺价时继续留空。不会用当前价格自动补其他日期。

在仓库根目录运行 `python3 capcom-price-tracker/rebuild_reports.py` 即可离线重建。包含 `[rebuild-only]` 的相关推送只执行测试和报表重建，避免在修复历史时追加一轮采样。定时及手动运行仍按原流程采价。

## 发售日元数据

`catalog.csv` 保留首批 73 款作品的 Steam 发售日。原有 49 款按 AppID 与 2026-10-02 的
`CAPCOM_Release_Presale_Analysis.xlsx` 研究表逐项匹配。该研究表以 Steam
`IStoreBrowseService/GetItems/v1/` 的登记时间为主；《Monster Hunter: World》采用
Steam 官方发售公告修正日期。新增 24 款的 UTC 日期取自各游戏的 SteamDB 页面，\n`steam_registered_at_utc` 留空；每行的 `release_date_source` 记录来源。

- `steam_registered_at_utc`：原研究记录的 Steam 登记时间（UTC）；新增旧作暂无该值。
- `steam_release_date_utc`：原研究核定的 UTC 发售日，保留例外修正。
- `steam_release_date_jst`：发售时刻换算成日本时间后的日期；新增 24 款按 SteamDB 的 UTC 时刻计算。

新作自动收录时，`steam_store_release_date` 记 Steam 美国区商店显示的发售日或待定文本；
商店日期不代表可验证的发售时刻，所以精确 UTC/JST 日期字段留空。日常自动发现从首次有效采样纳入分母；CAPCOM 的离线历史补算另用已核对的发售日期和更早的付费预购价格证据确定历史资格起点，见下文。

## 自动发现新作

- 每天通过 Steam 美国区商店搜索检查各发行商的已知名称，按 AppID 去重。对应排除表和主清单中的 AppID 不会被重新收录。
- 已确认发行商的付费本体，如即将推出或商店日期不早于该发行商的追踪起点，优先选唯一可核验的标准购买包。没有标准版时，对可识别的完整特别版按**美区原价**排序，选择原价最低的一版；独立 DLC、升级包、试玩和其他作品的捆绑包不参与选择。特别版的附属 App 必须能核验为本体 DLC；原价并列或无法确认时保留待核对。
- 选定购买包的美元价格须有效并与商店购买选项一致。首次采价成功后，主清单和当次数据一起提交。特别版的选择理由同时保存到清单的 `tracking_note` 和当轮查新报告；Power BI 导出列不变。
- 已开放美国区付费预购的本体可加入；仅有商店页的作品保留为 `pending`。旧作、版本不明确、地区或价格无法核验的候选留为 `review`，请查看 `data/discovery/latest.json`。免费本体、DLC 等非目标类型标为 `excluded`。
- 折扣比例从新作首次采价成功的日本日期起包含该游戏。当天若采到折扣，同时计入分子；以前的日期保留原来的分母。不会推断未观察到的价格或折扣。

## 数据文件

| 路径 | 内容 |
|---|---|
| `data/raw/<run_id>.jsonl` | 每次请求完整响应、请求 URL、响应头及观察时间 |
| `data/snapshots/<run_id>.csv` | 当次成功采价游戏各一行的不可变快照 |
| `data/collection_status/<run_id>.json` | 当次预期游戏、采价成功游戏与错误 |
| `data/discovery/latest.json` | 最近一次查新的来源、候选和处理结果 |
| `data/powerbi/snapshots_files.json` | 全部采样文件的有序清单，含最新的 `snapshots.csv` |
| `data/powerbi/daily_games_files.json` | 逐款日表的文件清单，每款游戏每天一行，含当天最高折扣、最低观察售价和采样次数 |
| `data/powerbi/daily_publishers.csv` | 日期 × 发行商；当天至少一次处于促销的游戏数 / 监测游戏数；缺失未解决时参与率留空 |
| `data/powerbi/collection_coverage.csv` | 日期 × 发行商；应采数、已观测数、缺失 AppID 和完整性状态 |
| `data/powerbi/historical_coverage_gaps.csv` | CAPCOM 无法确定促销状态的游戏、连续日期区间及原因 |

新运行时写新 raw 和 snapshot 文件，随后重建 Power BI 用的 CSV。历史采样保留在 Git；
采样全表仍保存旧 49 款观察值。API 采样口径从首次 73 款完整采样（2026-11-06）开始，
新规则使用当日有效清单的不同 AppID 作为预期分母，并与当日成功观察核对。一天两轮中任一有效观察即可覆盖该游戏，当天采到任何促销即计入促销；单轮失败但另一轮成功时，当日结果仍可完整。旧运行未记录预期清单的日期继续保留原观察口径。自动扩容不会让旧 49 款口径重回报表，也不会移除已发布的 73 款日期。

### 导入历史价格

2026-11-12 核对后，CAPCOM 有效清单由 73 款增至 79 款，新增 Bionic Commando、Bionic Commando: Rearmed、Remember Me、Dungeons & Dragons: Chronicles of Mystara、DuckTales: Remastered 和 The Disney Afternoon Collection。均使用独立美元本体包，不使用多人份数包或跨游戏捆绑包。另 10 个美国区不可购 AppID 不加入；Devil fight（1251290）的发行主体未获确认，留在排除表等待人工核验。详见 `capcom_scope_review_20261112.csv`。

用户提供的 79 份原始 CSV 保存于 `data/history/capcom/sources/`，原始字节及 SHA-256 可复核。
2026-11-13 已处理全部 79 款，合计还原 205,080 条游戏日记录。`review.csv` 的 `approved` 表示采用已核对规则，`approved_partial` 表示仍有明确未知区间，均不代表整款作品所有日期完整。

`reviewed_periods.json` 逐款记录资格起点、分段基准价、版本口径和依据。历史原文件只有成交展示价，没有每条记录的原价、折扣标签或 Package ID；基准价按复核后的价格变动及反复出现的正常价格平台**推断**，不冒充发行商公布的历史改价时刻。永久改价从对应源事件切换基准价，不把其后所有日期算作促销。高于该段基准价的短时跳价、0 价和空值保留未知，不补 0 或 100% 折扣。`data/powerbi/historical_price_intervals.csv` 保存每个可用价格区间及其基准价，`data/powerbi/historical_unknown_intervals.csv` 保存源事件级缺口。

用户已同意按 AppID 衔接当时的完整本体版本，例如 RE5 原版至 Gold、RE6 原版至 Complete、DMC5 原版至 +Vergil，每款仍只计一次。历史包号未经证实的日期，逐款日表的 `package_id` 留空，`tracked_edition` 标明历史完整本体；实际 API 采样日仍使用已验证的购买包。Revelations 2 的 Episode One 单章节不能代表完整本体，其 2015-02-25 至 2024-12-17 JST 的整款促销状态保留缺失。大逆转裁判早期 $59.99、Village 早期 $79.99 等版本归属不明确区间也不强行换算；洛克人 EXE 两个分卷的合集预购价不重复当作两个独立分卷预购。

历史整体参与率已接入原来的 `daily_publishers.csv`。范围是**目前已核对的 79 个 CAPCOM AppID 在当时的符合条件作品**，不是 CAPCOM 历年来所有发行作品，也不含被用户明确排除的作品。已核对发售日之前有有效完整本体付费预购证据时，从该证据起纳入；尚未开卖的作品不倒填分母。已确认历史停售再上架的 DuckTales 在相应不可购区间退出分母，观察边界及官方停售依据保存在计划中；仅有 0 价的 DMC5 等不据此自动断定停售。

某日有任意已知正时长促销即可确认该游戏当天参与；无促销的历史日期需要覆盖当天全部可购时间，API 采样日沿用观察规则。任何符合条件游戏当天状态未知时，保留完整分母，`games_on_sale` 和 `sale_share` 留空，缺失 AppID 写入 `collection_coverage.csv`，连续缺口写入 `historical_coverage_gaps.csv`。2024-12-18 至当前 2026-11-13 的 CAPCOM 整体日参与率连续完整。更早日期按实际完整性发布，不将缺失作品当作未促销，也不把分母缩成有数据的作品数。

历史价格比例换算的 `max_discount_percent` 为四舍五入估计值，可能与 Steam 当时显示的整数折扣不同；二元促销判断直接比较最终价与该段基准价。所有历史行 `sample_count=0`，不增加实际采样次数。新增自动发现作品仍会从首次有效采样日起进入分母，无须预先具备历史 CSV。
每轮 Actions 在采价前先运行 `rebuild_reports.py`，恢复已保存但尚未汇总的不可变快照并重建日表，价格采集继续完成后续观察。历史重建不需要额外请求 Steam。

已导入 Football Manager 26（3551340）的 SteamDB 美国区原始导出。原文件、SHA-256、核验基准价、价格区间及每日覆盖边界保存于 `data/history/3551340/`。
UTC 原始时间转换为日本时间，使用左闭右开区间；某个日本日期内只要有正时长的促销，就记为 1。
本次覆盖 2025-09-11 00:00:03 至 2026-11-09 17:42:11 JST，425 个日期，其中 164 天有促销。最后一天仅覆盖到该时刻，不推算至今天。
此为原始单款导入的归档版本。2026-11-17 用户重传的 FM26 文件已在 SEGA 审核目录更新为 427 天，补齐 11 月 9 日尾日缺口；原归档文件保留，不重复加载。

`Historical Low` 不作为原价。折扣率根据已核验且在该履历中保持不变的 $59.99 基准价推算，包含预购优惠。
若未来文件涉及永久改价，须先核验分段原价，不能直接用本次固定基准价处理。
空售价不当成 0；不同时间点缺价的区间不填充。同一末端时间戳的空值保留在原文件中。

历史还原行的 `sample_count` 为 0，表示不是 API 采样；观察时间列保留支持该日价格的原始事件时间，覆盖边界详见历史目录。
自动采样快照不改写。每日重建时加载导入历史；重叠日期合并当天最高折扣和最低售价，但不增加 API 采样次数；购买包或版本不同则停止并要求复核。
逐款日表保持原有 12 列，完整历史请使用下方的合并查询。
单款历史不足以计算整个发行商的历史参与率。FM26 的单款导入不改变 SEGA 历史整体日表；CAPCOM 使用上文明确的完整范围和逐日完整性校验补算。

```bash
python capcom-price-tracker/import_history.py \
  --input price_history.csv --catalog capcom-price-tracker/catalog_sega.csv \
  --appid 3551340 --currency USD --source-timezone UTC --list-price-usd 59.99
```

相同文件重复执行不会重复增加记录。已有 AppID 的不同历史文件须先复核覆盖范围，再决定替换方式。

## KONAMI 历史补算（2026-11-13）

已导入上传的 55 个源文件：53 款现有付费本体全部齐备，额外 2 个不独立销售的合集附属内容保留原始文件、排除统计。还原 101,380 个游戏日；永久改价按分段基准处理，《合金装备》单作的合集预购期不重复计算。历史基准与折扣率是源事件推定，未冒充官方历史折扣字段。

KONAMI 历史整体参与率接入原有 Power BI 地址，2026-02-07 至 2026-11-13 连续完整。更早仍缺 39 段、907 个游戏日（主要为 2013 年前稀疏价格、零价、1 美分异常及首发日边界），对应 253 个发行商日期留空。详见 [补算报告](KONAMI_HISTORY_BACKFILL_20261113.md) 和 [`data/powerbi/konami_historical_coverage_gaps.csv`](data/powerbi/konami_historical_coverage_gaps.csv)。

审核计划和 55 个原始 CSV 保存在 `data/history/konami/`。每次重建自动核验 SHA-256 并还原历史，后续自动采价继续合并；原有 CAPCOM 审计文件保留，新审计文件使用 `konami_` 前缀。

## SEGA 历史补算（2026-11-17）

104 款在售作品的历史源文件已齐；另保留 FM26、旧版 Sonic Generations 和 Yakuza 3 Remastered 的可单独购买时期，合计 107 个历史身份。111 份当前审核源文件包含重新导出的 FM26，4 个既有排除项仅保留原始数据。还原 281,507 个游戏日（FM26 更新为 427 天），完整的发行商日期为 4,699 天，仍缺 101 段、5,924 个游戏日。2026-11-09 的 SEGA 参与率已恢复为 19/105＝18.10%，2025-12-13 至 2026-11-17 连续完整。

按用户明确口径，比已审核正价少 1 美分的价格统一视为未促销，保留实际源价格，规则仅应用于 SEGA。两款旧作在转为跨游戏合集购买后退出单作范围；209.55 等合集/异常价不作为单作原价。完整本体的版本衔接、永久改价、短暂异常与已核实停售均有逐款计划。

Power BI 原连接地址和列结构不变；新增审计文件位于 `data/powerbi/sega_historical_*.csv`。详见 [SEGA 补算报告](SEGA_HISTORY_BACKFILL_20261117.md)。FM26 的旧源文件和既有游戏日输出不改写，重建时避免重复导入。其余 18 家发行商本次补算输出不变。

## 运行与验证

```bash
python3 capcom-price-tracker/collector.py --discover
python3 -m unittest discover -s capcom-price-tracker/tests -v
```

GitHub Actions 工作流应放在**仓库根目录**的 `.github/workflows/capcom_prices.yml`。
只有它位于默认分支后，定时触发才会开始。也可以在 Actions 页 `Run workflow` 手动执行一次。
此项目使用仓库自带的 `GITHUB_TOKEN` 提交数据；若仓库设置禁止 Actions 写入，需要开启工作流的
`Read and write permissions`。请先确认已有的新快照被成功提交，才认为自动追踪已运行。

## Power BI Desktop：原生矩阵热力图

逐款表使用 [合并查询](daily_games_combined.pq)。发行商汇总通过 **获取数据 → Web** 读取下方地址。公开仓库的数据源凭据选匿名。

```text
https://raw.githubusercontent.com/shashaxiaozi1/steam-promo-roadmap/main/capcom-price-tracker/data/powerbi/daily_publishers.csv
```

Power Query 把第一行提升为标题；`date_jst` 设为日期，`appid` 和 `package_id` 设为文本，
`max_discount_percent`、`games_monitored`、`games_on_sale` 设为整数，`sale_share` 设为小数/百分比。

1. **发行商层**：插入矩阵，行=`publisher`，列=`date_jst`，值=`sale_share`（汇总选择最大值），
   将值格式设为百分比，并对值设置背景色条件格式：0 为浅灰、1 为深红；关闭合计。
2. **游戏层**：另一个矩阵，行=`game_name`，列=`date_jst`，值=`max_discount_percent`（最大值），
   背景色条件格式：0 为浅灰、100 为深红；在此页加 `daily_games[publisher]` 切片器。

如需表格显示当天是否促销，也可在游戏层使用 `is_on_sale_any`。两层的日期均按日本时间分组。

### 读取全部逐款历史和后续分卷

在 Power BI 的 **转换数据** 中选中现有逐款查询，把 [daily_games_combined.pq](daily_games_combined.pq) 的 M 代码复制到 **高级编辑器**，保留原查询名和已有的自定义步骤，然后 **关闭并应用**。查询会按 [daily_games_files.json](data/powerbi/daily_games_files.json) 自动读取所有分卷。发行商汇总仍使用原地址。

2026-12-27 调整后，原三份 CSV 合并仍覆盖全部游戏日。单独读取主表会漏掉部分早期历史。只写死三个文件名的旧查询应在首次新增分卷前改用上述清单。

- `daily_games.csv` 保留最新采样和下列两组以外的历史。
- `daily_games_koei_tecmo_history.csv` 包含光荣特库摩和万代南梦宫的历史回填。
- `daily_games_square_enix_history.csv` 包含 Square Enix 的历史回填，以及其他尚未分组的 2022 年以前的回填记录。

逐款日表与采样全表按 UTF-8 编码后的字节数自动分卷，每份最多 90 MiB，含表头。写满的旧卷按 `_part_0001.csv` 等编号，原文件名保留最新一卷。读取完整采样请按 [snapshots_files.json](data/powerbi/snapshots_files.json) 的顺序合并。自动采价、离线重建、历史导入均遵循相同规则。

Power BI Service 发布之后，仍需在语义模型中单独配置**计划刷新**；GitHub 更新 CSV 不会主动推送到报表。
Power BI Desktop 的“刷新”可以先手动验证链路。历史 CSV 会随采样增加；此 MVP 暂不做两年滚动窗口或三日合并。

## 万代南梦宫与下架处理

- 万代南梦宫以 Steam 商店 Publisher 署名为准，D3PUBLISHER 等单独主体不并入。首批清单 127 款，包括明确选择的《Tales of ARISE》Beyond the Dawn Edition（954140）与《DARK SOULS II》DX9 Bundle（58135）。Star Trek（203250）留在排除表，不采价。尚未开售的作品可继续由查新发现。
- 每天 09:17 JST 的任务对各发行商的有效 AppID 检查美国区购买选项；每天 09:17、21:17 JST 均采价。手动运行也检查购买选项。
- 最近五个日本日期里，三个不同日期的有效 Steam 响应都明确显示美国区不可购，且同发行商其他作品的响应通过健康检查，才将该 AppID 标记为退役。主清单保留原行及 `tracking_status=retired`、近似停售观察时刻、退役生效日和原因；`data/lifecycle/` 保存证据。退役游戏停止请求价格和自动重新收录，重新上架需人工核验后恢复。一次缺价、限流、网络故障和仍存在其他购买包均不触发移除；批量异常会暂停下架判断。
- 从首次可靠不可购观察日开始退出分子和分母；若该日仍有有效采价，则保留该日并从最后有效采价日的次日退出。精确停售时刻未知时明确标为近似观察时刻，不使用续作发售日代替。原始快照和退役前历史完整保留，退役后的游戏日表不补 0。仍在有效清单中的缺价项保留预期分母，参与率留空，其他游戏和发行商继续更新。
- 各发行商使用单独的 Actions runner，依次写入相同的 Power BI 日表，原有地址和列不变。新增发行商从首个有效采样日开始出现，未采样日期不填 0。

2026-11-12：用户确认 Football Manager 26（3551340）已停售，采用最早保存的不可购观察 `2026-11-11 19:49:24 UTC`（日本时间 11 月 12 日 04:49:24）作为近似时刻。最后有效采价在 11 月 11 日 JST，故从 11 月 12 日退出分母；105 行 SEGA 主清单保留，其中 104 款继续采价，FM26 的 425 日导入履历和原始快照保留。FM27 继续独立追踪。

明确要求彻底移除的 Devolver Digital、Company of Heroes: Opposing Fronts（9340）及 Tales of Valor（20540）仍维持删除；退役规则不恢复这些排除项。退役游戏仍可导入停售前的历史记录，不会因此恢复自动采价。

## KONAMI 与 KOEI TECMO

- 首批清单用已有 AppID 与 Steam 美国区搜索结果核对。以商店 Publisher 署名为准：`KONAMI` 和 `KOEI TECMO GAMES CO., LTD.`。不因开发商或母公司相同而并入其他发行商的游戏。
- 2026-11-10 首批核对了 64 个 KONAMI 候选、116 个 KOEI TECMO 候选，分别收入 53 和 107 个标准购买包。共享一个购买包的附属 AppID 不单独计数。
- 付费预购按普通采价处理；观察到折扣即计入促销。免费本体、试玩和非本体内容不计入。核对结果见 `publisher_onboarding_20261110.csv`。
- KOEI TECMO 另补入已确认的 `DYNASTY WARRIORS 9 Special Weapon Edition`（414762）、`WARRIORS OROCHI 4 Ultimate`（426467）及 `NINJA GAIDEN: Master Collection`（575623）。合集的三个 AppID 只按一个购买包计数。

## SEGA 与 SQUARE ENIX

- 按 Steam 商店的 Publisher 署名归属，署名含 `SEGA` 或 `Square Enix` 的作品分别纳入；仅为开发方或仅由其他发行方署名的作品不并入。审核来源是已有 AppID 与 Steam 美国区搜索结果。
- 2026-11-10 首批核对了 126 个 SEGA 候选和 166 个 SQUARE ENIX 候选，分别纳入 107 和 146 个可验证的购买包。
- 首批购买包、版本例外和暂不纳入的原因见 `publisher_onboarding_sega_square_enix_20261110.csv`，长期版本说明保存在各自的 catalog。

## 后续发行商

新增一家时，在 `publisher_config.py` 配置 Steam 发行署名、自动发现起点和文件名词干，并提交核验过的 catalog 与排除表。GitHub Actions 从同一份配置生成采价任务。每家用独立 runner，按顺序发布现有的 Power BI 数据表，避免覆盖其他发行商刚写入的数据。

| 批次 | 发行商 |
|---|---|
| 1 | Paradox Interactive、Valve |
| 2 | Focus Entertainment、2K、Rockstar Games、Warner Bros. Games |
| 3 | Electronic Arts、Ubisoft、Activision、KRAFTON, Inc. |
| 4 | Bethesda Softworks、Xbox Game Studios、PlayStation Publishing LLC |

第一批保留 Paradox Interactive 72 款、Valve 18 款，详见 `publisher_onboarding_west_batch1_20261110.csv`。

第二批核对了 231 个 Steam AppID，纳入 Focus Entertainment 72 款、2K 79 款、Rockstar Games 13 款、Warner Bros. Games 51 款。详见 `publisher_onboarding_west_batch2_20261110.csv`。第三批核对了 437 个 Steam AppID，纳入 Electronic Arts 146 款、Ubisoft 141 款、Activision 66 款、KRAFTON 20 款。详见 `publisher_onboarding_west_batch3_20261110.csv`。第四批核对了 178 个 Steam AppID，纳入 Bethesda Softworks 56 款、Xbox Game Studios 68 款、PlayStation Publishing LLC 24 款。详见 `publisher_onboarding_west_batch4_20261110.csv`。

永久免费游玩（Free to Play）的本体不采价，也不进入促销率分母；付费本体限时降到零仍属于促销。

## Square Enix 历史回填（2026-12-15）

从 146 款跟踪作品中匹配 137 款的美国区价格记录。历史明细始于 2013-07-26 JST，首个完整发行商日为 2013-07-27。至 2026-11-09 共 351,602 个游戏日，含 71,367 个促销游戏日。自 2026-11-10 起全部使用原自动采样。逐款查询应按上方清单合并，发行商汇总网址不变。

`data/history/square_enix/sources` 保存 SteamDB 美元导出的 UTC 时间与成交展示价两列。末行空价为 2026-11-09 15:00 UTC 的排他截点，用于在 JST 午夜切换到自动采样。按 AppID 串联当期本体，历史 Package ID 留空。基准价按反复恢复的价格、长期价格及改价时间分段推定，详见 reviewed_periods.json。历史折扣按分段价格四舍五入推算。2013-07-25 前稀疏报价、无法判定的版本、零价及异常高价保留未知。首日按首次有效价格事件确定，若商店发售日明显更早则保留缺口。FFVII 新版 3837340 从首次报价 2026-02-24 UTC 起算，旧版 39140 的发售日不外推到新版。

缺少美元历史文件的 AppID 为 242980、243000、243020、245010、319630、346830、574050、921590。1265920 的单品报价与跟踪合集口径未核实。这 9 款从实际采样开始纳入；历史分母只覆盖当时符合条件的已匹配作品。覆盖不足的日期不发布参与率，详见 `data/powerbi/square_enix_historical_coverage_gaps.csv`。

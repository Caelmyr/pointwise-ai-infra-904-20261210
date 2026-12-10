# 沙画装带与放映接口

## SA1 涂层带

`SA1` 为三个 ASCII 字节。此后是连续命令，没有记录分隔符。数据字节不能解释为命令。源位置从完整带的第 0 字节起算，区间包含首字节、不含尾端。普通带支持以下命令：

| 操作 | 字节参数 | 约束 |
|---|---|---|
| `O` | 层号 `u8` | 1 至 32，首次打开该层 |
| `D` | 起格和数量各 `u8`，后跟每两色一字节的色带 | 起格 0 至 5，实际格数不能越界。每字节先高后低，0 透明，1 至 9 为砂色，奇数格尾低半字节为 `F` |
| `C` | 无 | 当前层已落砂，关层后不可重新打开 |
| `F` | 字节数 `u8`，再跟同数量 UTF-8 字节 | 字节数 1 至 48，名称可打印且在带内唯一，标幕发生于关层之后 |
| `R` | 目标层号、起格、格数各 `u8`，后跟 ⌈格数/8⌉ 个遮罩字节 | 各层均已关闭且目标层已存在，范围不出六格。每字节先读最高位，尾字节未用位为零；位为 1 的格从目标层擦成透明，其余格不变 |
| `S` | 两字节大端计数 | 等于前面操作数，至少已标一幕，带在该操作处终止 |

每次 `D` 替换打开层在该范围的色号；各层按打开先后从底往顶叠加。`R` 只改目标层已关层后的存砂，此前标下的幕仍反映当时的画面；命令记录给出目标层、请求格位和实际擦除格位，可对照原带字节范围复核。闭层和已拍画面保留拍下当时的布局。`fixtures/veil.sa1` 与 `fixtures/veil-control.sa1` 是馆方新设备的原始样本。

## 工作台与状态

- `import [{"name":"take-one","pieces":["53","4131", "…"]}]` 收每段的连贯十六进制文本，原始带缺封带或含错时返回 `denied` 及首个错误位置。档名和内容固定绑定。`scan` 回读整个报告，`raw [name,start,stop]` 给实存源片。
- `extract [tape,edit,names]` 按选定名称提取完整格宽。`edit [{"name":"plate","label":"砂色","width":3,"frames":[{"name":"第一幕","colors":[2,0,3]}]}]` 保存手工展卡初稿。可以从 `proof` 和 `edit-plan` 读回检查。`condense [source,edit]` 把偶数格宽的稿按相邻两格取较大色号并成半宽快览稿，来源仍指向原稿。
- `screen [{"name":"glass","slots":9,"supported_widths":[3,6]}]` 登记设备。`issue [{"exhibit":"workshop","screen":"glass","edit":"plate","card":"public-card"}]` 按稿实际占用格数签卡，每个展项只限一张，并接受同一签发的重放。`docket` 回读展卡总量，`card-frames` 返回所有幕。
- `mount [screen,exhibit]` 装载一张卡。`advance [screen]` 上屏下一幕并写一张回执；`advance [screen,action]` 带上客户端动作标识时，同一标识重送只回首次的放映结果，不多切一幕、不另写回件，新标识才继续走幕。`panel [screen]` 读取实显画面和下一幕指针，`history [screen,after,limit]` 顺序读回件，`receipt [screen,number]` 查一张回件。回件含放映轮、卡、幕名、幕号、格宽、实显颜色及摘要。
- `programme` 以 `name/screen/exhibit/stops` 编制播放提示，`stops` 每项带 `minute/frame/note`。`rehearse [name]` 从节目单装卡，`cue [name,minute]` 在该幕开始时或以后走一次放映，`witnessed` 查看对应的实显证据。

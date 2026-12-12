# 简体中文

Simplified Chinese (zh-Hans): the headings and labels of a narrative written in
it, and how to write it.

## Headings

| English | Translation |
|---|---|
| Abstract | 摘要 |
| Terminology | 术语 |
| Appendix | 附录 |
| Glossary | 词汇表 |
| SMEs | 领域专家 |
| References | 参考资料 |
| Sources read | 已读来源 |
| Citations | 引用 |
| Metadata | 元数据 |
| Context | 背景 |
| The problem | 问题 |
| What happened | 经过 |
| Why | 原因 |
| The ideas at work | 背后的原理 |
| Outcome | 结果 |
| Lessons | 经验教训 |
| Before you read | 阅读之前 |
| Where to go next | 延伸阅读 |
| The choices | 候选方案 |
| When to choose which | 如何选择 |
| At a glance | 一览 |
| Dimensions to think through | 考量维度 |
| Pitfalls | 常见陷阱 |
| Overview | 概览 |
| Definition | 定义 |
| In short | 简而言之 |
| Precisely | 精确定义 |
| Key ideas | 核心要点 |
| Boundaries | 边界 |
| The map | 全景图 |
| The main items | 主要内容 |
| Tensions and trade-offs | 张力与权衡 |
| Classic case studies | 经典案例 |
| Applying them | 实际应用 |
| Shared examples | 共享示例 |
| Background | 背景知识 |
| The core idea | 核心思想 |
| How does it work? | 它是如何工作的？ |
| Variants | 变体 |
| Design decisions and trade-offs | 设计决策与权衡 |
| Limitations and failure modes | 局限与失效模式 |
| Misconceptions | 常见误解 |

## Labels

| English | Translation |
|---|---|
| (optional) | （可选） |
| Key takeaways | 要点 |
| Term | 术语 |
| Person | 人员 |
| Why them | 理由 |
| Ask them | 可以请教的问题 |
| Dimension | 维度 |
| Figure | 图 |
| Our own reasoning, after a statement or on a section's heading: a conclusion, comparison or example no cited source states. | 我们自己的推理，标在陈述之后或章节标题上：引用的来源中没有的结论、比较或例子。 |
| A gap, after a statement or on a heading: something the question needs that the sources don't answer. | 缺口，标在陈述之后或标题上：问题需要、而来源没有回答的内容。 |
| A reader's annotation: a quote block at the end of a section, a reader's own view, agreed with them before it was written; the date and username say when and whose. Not a source. | 读者批注：章节末尾的引用块，是读者自己的看法，写入前已与其确认；日期和用户名说明何时、由谁写的。不是来源。 |

## Book

| English | Translation |
|---|---|
| Contents | 目录 |
| About this book | 关于本书 |
| See also | 另见 |
| Volume {n}: {title} | 第 {n} 卷：{title} |
| Chapter {n}: {title} | 第 {n} 章：{title} |
| {n} {title} | {n} {title} |
| Appendix A: Sources | 附录 A：来源 |
| Appendix B: Glossary | 附录 B：词汇表 |
| Appendix C: Open questions | 附录 C：待解问题 |
| Version | 版本 |
| Date | 日期 |
| Commit | 提交 |
| License | 许可证 |
| Published | 发布日期 |
| Cited by | 引用于 |
| Kind | 类别 |
| Its terms are in {link}. | 本部分的术语见{link}。 |
| Known issues | 已知问题 |
| {n} min read | 阅读约 {n} 分钟 |
| About {n} min read. | 阅读约 {n} 分钟。 |
| Read first: {links} ({section}). | 请先读：{links}（{section}）。 |
| about {n} min | 约 {n} 分钟 |
| {n} min | {n} 分钟 |
| Original | 原文 |
| The narratives in this book are the wiki owner's work. Every source belongs to its authors: the book links to it and quotes it briefly, but never copies it. | 本书中的叙述是 wiki 所有者的作品。每个来源都归其作者所有：本书链接到来源并简短引用，但从不复制。 |
| The narratives were written by an LLM and reviewed by the owner. | 这些叙述由大语言模型撰写，并经所有者审阅。 |
| This book is a snapshot of the wiki at the commit on its cover. | 本书是 wiki 在封面所示提交时的快照。 |
| A number in brackets, such as [3], is a citation: it links to the source's entry in Appendix A, which links to the original. | 方括号中的数字（如 [3]）是引用：它链接到附录 A 中该来源的条目，条目再链接到原文。 |
| Made by {tool} and {models}, from {source}. | 由 {tool} 与 {models} 根据 {source} 制作。 |
| Made by {tool}, from {source}. | 由 {tool} 根据 {source} 制作。 |

## Release

| English | Translation |
|---|---|
| Released while these checks failed: | 发布时以下检查未通过： |
| Since | 自 |
| First release | 首次发布 |
| narratives | 篇叙述 |
| sources | 个来源 |
| New narratives | 新增叙述 |
| Updated narratives | 更新的叙述 |
| Removed narratives | 删除的叙述 |
| New sources | 新增来源 |
| Nothing in the wiki changed since the last release. | 自上次发布以来，wiki 没有变化。 |
| Open questions | 待解问题 |
| Book | 书 |
| none: turn a format on in Config.toml's [structural-llm-wiki-release] | 无：在 Config.toml 的 [structural-llm-wiki-release] 中开启一种格式 |

## Writing

- **Register:** plain written Chinese for an engineer (书面语), short sentences, no slang and no filler such as 值得注意的是 or 众所周知.
- **Terms:** on first use, the Chinese term with the English in full-width brackets, 一致性哈希（consistent hashing）, then the Chinese term alone, the same one every time. A term with no settled Chinese translation stays English. Code, commands, file names and API names stay as written.
- **Punctuation:** full-width in Chinese text, ，。：；？！（）, with “” for quotation marks and 《》 for the title of a paper or book; half-width in code, formulas and numbers.
- **Spacing:** a space between Chinese and a Latin word or a number (使用 3 个副本，每个 key 一个), none next to full-width punctuation.
- **Citations and markers:** inside the sentence, before its full stop, after a space: 键只会移动到相邻节点 [3]。 A marker the same: 这是我们的推断 [→]。
- **Quotations:** a quotation from a source in another language keeps its words, in “”, with its translation after it in full-width brackets: “each node is assigned a random position”（每个节点被分配一个随机位置）[2]。
- **Numbers:** Arabic numerals, with the source's units.

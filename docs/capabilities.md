# 能力与依赖

以下为使用前的简要说明，具体行为以各 Skill 的 `SKILL.md` 和脚本为准。安装 Skill 会提供工作指令；实际操作仍取决于宿主 Agent 的工具与权限。

| Skill | 使用前检查 |
| --- | --- |
| `yang-ai-daily-digest` | 需要访问 RSS；依照所选模型方式配置 API 或 Codex CLI。 |
| `yang-ai-people-tracker` | 面向个人追踪表，说明中包含特定项目路径和模板依赖。 |
| `yang-anti-boring` | 文字分析与编辑指令；依宿主工具执行。 |
| `yang-cover` | 包含角色参考素材；生成图片需支持参考图的图像工具。 |
| `yang-douban-movie-collector` | 涉及本地 Excel、网络检索及个人收藏仓库同步；表格属于本机数据。不同客户端的安装目录可能各有独立副本；写入前应核对正式表，内容不同不能自动合并。 |
| `yang-fable` | 寓言写作指令；依宿主工具执行。 |
| `yang-maintain-bookmark-tables` | 包含读写 Excel 和 URL 检查脚本；按具体操作检查 Python 依赖及网络。 |
| `yang-product-research` | 研究方法论；外部搜索和引用核验取决于可用工具。 |
| `yang-szxs-gzh` | 个人公众号流程；包含核验外部黄历与电影信息的步骤。 |
| `yang-x-spsz` | 个人账号内容与视觉方案；事实核验和图片生成取决于可用工具。 |
| `yang-zhen-fmt` | 图像生成工作流；配置中包含个人输出路径，需要相应模型凭证及网络。 |

表格是能力概览，不代表安全审计或每项功能均已在所有环境运行。不要将真实密钥、私人表格或本机运行结果提交到公开仓库。

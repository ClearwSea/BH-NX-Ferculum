# 来源

本项目基于 2026 年 11 月 1 日版本，提供指定客户端的兼容实现与构建参考，不代表最新开发进度。

第三方源码版本见 dependencies.lock.json，文件来源与 SHA-256 见 files.json。第三方代码的作者及许可声明见原文件与 THIRD_PARTY_NOTICES.md。

## v0.2.0

- android32 的程序头限制及异常记录改动已合入 `source/so_util.h` 和 `source/exc_handler.c`。直接使用仓库中的版本，无需再次打补丁。具体路径与哈希见 dependencies.lock.json 的 runtime_changes。
- FFmpeg 上游包装脚本和项目脚本分别记录。八个构建归档的下载地址与摘要见 source-urls.json、sources.sha256。
- tools/client 中的代码来自本项目 NX 兼容工作和前期 1.9 维护工具。战斗适配中列出的历史供体是来源说明，实际执行的是内联函数。对照用的客户端库、游戏资源和服务端业务没有包含在内。
- The android32 header-limit and exception changes are already integrated. Upstream and local FFmpeg script hashes are recorded separately. Client tooling adapts the project's NX and earlier 1.9 maintenance sources. Only the inlined combat adapters are required. Game binaries, data and backend business logic remain external.

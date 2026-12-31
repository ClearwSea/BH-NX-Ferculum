# 接入说明

## 客户端

客户端 APK、ARMv7 原生库和资源放在仓库外。`poc/m3_boot/source/port_config.h` 定义目标包名及 SD 路径，调整时同时检查资源安装、网络桥接和服务端目录。

特殊补丁位于同一源码目录，包含固定地址和指令检查。应先核对目标库哈希，再决定是否沿用；版本号相同不能代替二进制匹配。

## 服务端

`local_server.c` 提供嵌入式 Python 与 `_nxipc` 内存通道。`references/bh3-1.9/python-server-host/` 提供启动入口模板。接收者提供 `nx_backend` 及自己的业务模块，并将兼容入口部署到配置的服务端根目录。

## 外部Python服务端

可以自行实现业务后端，也可研究[已公开的BH2017-LOCRENASCI服务端源码](https://github.com/ClearwSea/BH2017-LOCRENASCI/tree/v0.1.0)，在仓库外适配为`nx_backend`。

接入时对接数据初始化、游戏会话处理器与HTTP处理器，并检查协议版本和资源布局。BH2017-LOCRENASCI的`server19_portable.configure`、`server19.GameHandler`和`server19_http.make_handler`可作为阅读入口；其`start`函数创建TCP/HTTP监听端口，NS内存通道需要使用本项目的托管入口。还需按客户端网络桥接配置返回的地址和端口。

## 资源与封装

游戏输入、服务端业务和初始数据由接收者自行组织。安装器使用 manifest.tsv 与 package.id 校验输入；原发行身份不能用于新资源包。

封装时需配置输入目录、程序身份、图标和外部工具路径。游戏内容、初始数据及密钥由使用者自行准备。

## v0.2.0 本地托管配置

从[独立构建流程](reproduce.md)开始。客户端库、实际运行资源和业务代码分别准备。公开候选与旧私有包的版本指纹不可互换。Android 业务源码链接仅供阅读，框架没有绑定业务发行版。

- 默认 SD 根目录为 `/switch/bh3_2017/`。在载荷根放置一行内容为 `local` 的 `server.txt`，本地 HTTP 端口 21118、游戏端口 21119。文件缺失会禁用传输。现有 PC 模式是独立配置，当前完整封装预检只覆盖本地模式。
- `python/stdlib`、`python/numpy` 与嵌入式 CPython 版本一致。`python/runtime` 放后端依赖。时区数据按后端需求放到 `python/tzdata`。`server-stage3/` 放托管模板、自行实现的 `nx_backend.py` 和所需模块，数据目录使用 `server-stage3/data/`。后端应准备可写数据、校验输入和初始化表缓存，完成后再返回处理器。保持存档提交与恢复顺序，初始化失败时禁止提前发送 ready。
- 旧入口若返回服务端模块、HTTP 处理器和文件数，需要返回模块上的 `GameHandler` 作为第一项。参见[托管契约](../references/bh3-1.9/python-server-host/README.md)。业务后端的原生库绑定、清单、地址和端口均需匹配，不要跳过校验。
- 在 `sdcard/` 下准备 `bh3-server19-resources/`、`bh3-server19-baked/`、`bh3-server19-metadata/` 和 `bh3-server19-audio/`。其中 `_baked/stringmap.txt` 和 `metaconfig.txt` 位于 baked 目录，`server19_story_voice.bnk` 位于 audio 目录。`Video/` 位于载荷根。编译使用原始格式的固定 packedHash 和 2170×725 公告比例，运行时仍需实际资源。
- `--local` 将存在的 `server-stage3/data/account.json`、`server-stage3/data/nx-stage3-owned.json`、`player-prefs.bin`、`controller-map.txt`、`auto-login.txt` 作为 S 类文件，仅在缺失时初始化。`auto-login.txt` 可选。其他用户数据请显式添加 `--seed`，默认 R 类会随资源更新。不要打包个人存档。
- 清单与程序标识匹配后才可封装。首次安装资源完成可返回 HOME，再次启动游戏。启动失败时按资源标识、网络配置、后端 ready、原生库、业务日志的顺序定位。使用新账号确认引导、出击、结算、领奖及重启持久化。

## Local profile

Use the [reproduction guide](reproduce.md). Put `local` in `server.txt` at the payload root. The standalone host uses HTTP 21118 and game 21119. Keep the matching Python standard library and NumPy modules in `python/stdlib` and `python/numpy`, runtime dependencies in `python/runtime`, optional time zone data in `python/tzdata` and host code and writable data in `server-stage3`. The resource directories listed above are external. Known user files are initialize-only in local mode. Mark other seed paths explicitly. Verify storage, backend identity and handler readiness before play. Relaunch after the initial resource install returns to HOME.

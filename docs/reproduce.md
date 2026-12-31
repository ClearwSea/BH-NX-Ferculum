# 从干净目录构建 / Clean-room build

v0.2.0 · 选择下面独立的任务。A 构建平台程序，B 准备外部客户端原生库，C 需要完整外部内容。设备运行单独验证。

Choose a task. A builds the platform binaries, B prepares native libraries from your APK, C requires your external content. Hardware acceptance is separate.

## A · 框架 / Framework

Linux x86-64，Docker，Python 3.11+，Git，Pillow 和有权使用的中文字库。下列操作在空的可写工作区进行。镜像内用户需要能写入工作区（默认 UID/GID 1000）。使用干净导出，避免旧前缀、生成文件和缓存影响结果。

Use Linux x86-64, Docker, Python 3.11+, Git, Pillow and a licensed CJK font. Use a disposable workspace writable by the container user (default UID/GID 1000). Start from a clean export.

```sh
export BH3_BUILD_ROOT="$PWD"
git clone --branch v0.2.0 https://github.com/ClearwSea/BH-NX-Ferculum.git BH-NX-Ferculum
cd BH-NX-Ferculum
python3 -m venv "$BH3_BUILD_ROOT/venv"
. "$BH3_BUILD_ROOT/venv/bin/activate"
python3 -m pip install Pillow lz4==4.4.5 unicorn==2.1.4
python3 -B -I tests/test_framework.py
export TOOLCHAIN_IMAGE="$(python3 -c 'import json;print(json.load(open("manifests/dependencies.lock.json"))["toolchain"])')"
docker pull --platform linux/amd64 "$TOOLCHAIN_IMAGE"
python3 tools/build/fetch_sources.py "$BH3_BUILD_ROOT/sources"
python3 tools/generate_boot_ui_font.py --font /path/to/your-font.ttf
sh tools/build/bootstrap.sh
```

将字体路径换成自己的文件。源码归档也可预先放在 `sources/`，文件名和 SHA-256 见 [sources.sha256](../manifests/sources.sha256)。脚本校验 8 个源包并构建 libnx32、Mesa、FFmpeg、CPython、NumPy 和最小示例。失败后在新工作区重新开始，保留失败日志。只想生成平台程序时可用下面的无游戏测试资源。

Replace the font path. The eight archives may be supplied offline in `sources/` with the exact names and hashes in the lock. The bootstrap builds libnx32, Mesa, FFmpeg, CPython, NumPy and the minimal example. Keep failure logs and retry in a fresh workspace. To exercise the main program build without game data, use this test-only resource.

```sh
mkdir -p "$BH3_BUILD_ROOT/probe/payload"
printf 'Framework build only\n' > "$BH3_BUILD_ROOT/probe/payload/test.txt"
python3 tools/resources/prepare_manifest.py --romfs "$BH3_BUILD_ROOT/probe" --header "$BH3_BUILD_ROOT/probe.h"
cp "$BH3_BUILD_ROOT/probe.h" poc/m3_boot/source/package_identity.h
sh tools/build/release-original.sh
(cd release-reference && sha256sum -c release.sha256)
python3 tools/packaging/check_shared_resource_entry.py --elf release-reference/release.elf --exefs release-reference/release.nsp --package-id "$BH3_BUILD_ROOT/probe/package.id"
```

示例产物为 `examples/minimal-app/bh3_m1_probe.nsp`。主程序的 `release.nsp` 仅含 ExeFS。检查器离线核对 ELF、解压后的 NSO、NPDM、入口调用、装载器上限、通信选择与安装标识。只对自己信任的编译产物使用。测试清单无法通过完整游戏预检。

The minimal example produces `examples/minimal-app/bh3_m1_probe.nsp`. The main `release.nsp` contains only ExeFS. Use the offline ELF, NSO, NPDM, ABI, loader, transport and installation-marker checks on trusted builds only. The test payload will fail the full local-profile preflight.

## B · 实验性客户端 / Experimental native client

仅支持 [recipe.json](../tools/client/recipe.json) 所列原始 1.9 APK。准备 Windows x64、CPython 3.13 或 3.14、[Zig 0.15.2 官方 Windows x64 ZIP](https://ziglang.org/download/0.15.2/zig-x86_64-windows-0.15.2.zip) 和 Capstone 5.0.9 的 Windows x64 wheel。原样提供两个归档，脚本校验其摘要。工作路径应尽量短，必须位于仓库外且尚不存在。

Use your own unmodified 1.9 APK matching the recipe, Windows x64, CPython 3.13 or 3.14, the linked official Zig zip and the pinned Windows x64 Capstone wheel. Supply the archives as downloaded. Choose a short, new directory outside the checkout.

```powershell
python -m pip download --no-deps --only-binary=:all: --platform win_amd64 capstone==5.0.9 --dest C:\nx-input
python -I -B tools/client/build.py --apk C:\nx-input\game.apk --zig C:\nx-input\zig-x86_64-windows-0.15.2.zip --capstone C:\nx-input\capstone-5.0.9-py3-none-win_amd64.whl --work C:\nx-build
```

成功后只取输出根目录的 6 个 `.so` 和原 APK（命名为 `game.apk`）放进外部 `payload/`。其余为本地分析输入、阶段文件和日志。所有阶段都校验输入或输出摘要，编译过程中不读取历史中间库。`result.json` 记录各阶段结果。输出库为 62,955,520 字节，18 个程序头，12 个可加载段。

Copy only the six top-level shared libraries and the original APK named `game.apk` to your external `payload/`. Keep analysis inputs, logs and intermediate files private. Each stage checks the pinned data. `result.json` lists the outputs. The candidate has 62,955,520 bytes, 18 program headers and 12 loadable segments.

| 版本 / Profile | libil2cpp.so SHA-256 | 范围 / Scope |
| --- | --- | --- |
| 公开候选 / Public candidate | `ef5c43e01bfe2458d6567c99d3433fe3df6e8ac55a39fe1e3f00e22ef97dd2d8` | 11 步离线构建，待实机验证 / 11-stage offline build, hardware pending |
| 历史私有组合 / Historical private combination | `3c47c6774dcceee5d54b4cdcc6c2d4eb3f0da87cbbf8d0b0ee08a5729023b867` | 仅供已有匹配环境对照 / Reference for existing matching installations |

保留离线资源、对话与战斗、界面、天气就绪、退出停声、视频方向、语音库及签到空值兼容。历史测试伤害倍率、随机天气、日常便利调整、料理与深渊规则、签到金币替换未带入。构建时只用资源格式常量与公告布局比例。实际运行仍需相应文本、图片和音频，游戏后端仍要配套。原始 APK 中的库与其他 Android 构建不能直接替代。

The recipe includes resource loading, dialog, combat and UI compatibility, weather readiness, voice cleanup, video orientation, voice-bank support and missing-item guards. It omits the historical test damage multiplier, random weather, convenience edits, cooking and abyss changes and coin substitution. Only format constants and layout dimensions are needed during compilation. Runtime data, artwork, audio and a compatible backend remain external. Other Android libraries are not interchangeable.

## C · 真实载荷 / Local profile

按[接入契约](integration.md)准备新的 `<romfs>/payload/`。A 中的测试资源只能用于 A。以下命令在独立构建副本中替换资源身份头。资源发生变化后重新生成清单和头文件，确保主程序重新编译。输出应使用新目录。

Prepare a new `<romfs>/payload/` following the [integration contract](integration.md). Replace the test identity in a disposable build copy. Regenerate the manifest and header and rebuild after every payload change. Use fresh output paths.

```sh
romfs=/absolute/path/to/romfs
python3 tools/resources/prepare_manifest.py --local --romfs "$romfs" --header "$BH3_BUILD_ROOT/local.h"
cp "$BH3_BUILD_ROOT/local.h" poc/m3_boot/source/package_identity.h
sh tools/build/release-original.sh
python3 tools/packaging/check_inputs.py --romfs "$romfs" --exefs release-reference/release.nsp
python3 tools/packaging/check_shared_resource_entry.py --elf release-reference/release.elf --exefs release-reference/release.nsp --package-id "$romfs/package.id"
```

静态预检只检查指定布局、已知哈希及明显缺项，不执行外部业务代码。另行验证真实 HTTP、游戏会话和进度持久化。需要封装时，复制本轮 `release.nsp` 为 `digital-local.nsp`，按[封装要求](developer-guide.md#完整安装包与卡带入口)准备外部工具、控制文件和权限。账号、原生库、资源与密钥不得提交。

Static checks cover the documented layout, known hashes and obvious omissions without executing backend code. Verify real HTTP, game sessions and persistence separately. For packaging, copy this build's `release.nsp` to `digital-local.nsp` and follow the [packaging requirements](developer-guide.md#完整安装包与卡带入口). Keep user data, libraries, assets and keys outside Git.

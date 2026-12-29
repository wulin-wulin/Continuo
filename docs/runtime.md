# Continuo 的 Windows 内置运行环境

在 Windows 10/11 x64、.NET Framework 4.8 和 Codex 环境下，运行 **Continuo-Setup-0.6.0.exe** 安装桌面程序。安装后从桌面快捷方式或安装目录的 `App/Continuo.exe` 启动。无需单独安装 Python、pip 或项目依赖。桌面程序可离线完成新建、升级和本地检查。使用 Codex 对话仍遵循客户端自身的登录和网络要求。

桌面程序在当前账户的 `%LOCALAPPDATA%\Continuo\Setup` 中用 `default-parent.txt` 和 `last-parent.txt` 分别保存固定的父目录和上次创建成功的父目录。新用户默认使用安装位置下的 `Projects`。旧版用户保留可用的固定位置或上次创建的位置。可在「设置」切换目录偏好。项目列表 `recent-projects.txt` 仅记录本机工作区路径和打开时间，移除列表项不会删除项目。以上记录不会随工作区备份。

再次安装会在原位置更新桌面程序。如要卸载，在 Windows 的应用设置中找到 Continuo。卸载保留工作区、备份及本机偏好。更新桌面程序不会自动升级工作区。

## 在 Codex 中打开项目

Continuo 通过 `--open-project` 将工作区的绝对路径传给已安装的桌面客户端，无需安装 Codex CLI。此功能取决于客户端版本。桌面程序只能确认是否发出了请求，项目是否已加入请在 Codex 中查看。它不会修改 Codex 全局配置、代替你确认信任或自动发送消息。

## 使用与检查

- 每个通过 EXE 创建或升级的工作区各自保存一份 `.continuo/python/`。日常对话只需在 Codex 打开包含 `PROJECT.md` 的工作区。无需设置系统环境变量，也无需保留安装器常驻。
- 在项目的「…」菜单中选择「检查工作区」可以核对本地状态。若要手动验证，在工作区根目录的 PowerShell 运行以下两行。第一行应显示 `Python 3.14.11`，第二行显示配置与工作台检查结果。

```powershell
.\.continuo\python\python.exe --version
.\.continuo\python\python.exe -X utf8 -B scripts/doctor.py
```

- 只有用户选择关键对话留档才会生成本工作区的 Hooks。命令使用本地运行环境，仍需在 Codex 审阅启用。移动目录后请用 EXE 的「升级工作区」刷新路径，再次审阅并验证。
- 升级前结束写入，另行备份个人作品。助理数据备份不含内置 Python。恢复时先把可信备份解压到**新的空目录**，再用 EXE 对解压出的工作区执行「升级工作区」，核验完成后才在 Codex 打开。
- 如提示运行环境缺失或文件被修改，保留原目录并用 EXE 检查。核实缺失的文件后，可用同版或新版 EXE 的「升级工作区」补齐。不要用系统 Python 覆盖其中的文件或向内置环境安装 Python 包。若升级仍受阻，可从可信备份恢复至新目录。
- 便携包 `Project-Assistant-0.6.0.zip` 供已有 Python 3.11+ 的用户使用。需要转为内置版时，用 Windows 桌面程序升级原工作区。已有内置运行环境的工作区继续用 EXE 升级。

## 随附软件与变更说明

| 项目 | 说明 |
| --- | --- |
| 运行环境 | CPython 3.14.11，Windows x86-64 嵌入版 |
| 官方文件 | [python-3.14.11-embed-amd64.zip](https://www.python.org/ftp/python/3.14.11/python-3.14.11-embed-amd64.zip) |
| 原始 ZIP 的 SHA-256 | `52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964` |
| 许可与声明 | 工作区中的 `.continuo/python/LICENSE.txt` |
| 工作区配置 | `python314._pth` 增加相对路径 `../../scripts`，用于加载本工作区受管脚本。 |

可在 [Python 3.14.11 的官方下载页](https://www.python.org/downloads/release/python-31411/) 核对 Windows embeddable package (64-bit) 的校验值。上表的校验值仅适用于官方原始 ZIP，核对 Continuo 安装程序时应使用同名的 `.exe.sha256` 文件。运行环境的隔离方式见 [Python 的嵌入版说明](https://docs.python.org/3.14/using/windows.html#the-embeddable-package)。

## 从源码构建时准备依赖

下面的步骤仅供开发者使用。构建机器需有 Python 3.11+。在完整源码根目录运行 `python -X utf8 -B tools/fetch_runtime.py` 下载并核验官方原始 ZIP。也可提前把核对过的同名文件放在 `.validation/v5/python-3.14.11-embed-amd64.zip`。在 Windows 上运行 `python -X utf8 -B tools/build_windows.py` 从本地缓存构建 EXE。源码包和便携包不含该缓存。

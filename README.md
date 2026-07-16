# EggParty-PC-Keyboard

蛋仔派对 PC 端自定义按键工具，完美解决官方无法将按键自定义为**鼠标键/侧键**的痛点。

## 使用方法

1. **寻找目录**：找到游戏安装目录（例如 `C:\Program Files\Netease\party_pc`）。
2. **定位文件**：打开 `\Documents\etc` 文件夹，找到 **`game_setting_file_new.db`**。
3. **导入修改**：将该文件导入本工具中，修改完后导出。
4. **覆盖生效**：用导出的新文件覆盖掉原来的同名文件即可。

> **提示**：修改前建议备份一份原文件，防止配置丢失。

## 本地构建方法

项目使用现代 Python 包管理工具 [uv](https://github.com/astral-sh/uv) 进行依赖管理与构建。

### 1. 环境准备
确保已安装 `uv`，如果未安装参考：
https://docs.astral.sh/uv/getting-started/installation

### 2. 初始化与同步依赖

在项目根目录下执行以下命令，自动同步所有依赖并建立虚拟环境：

```bash
uv sync
```

### 3. 本地运行

```bash
uv run gui.py
```

### 4. 打包为单文件 EXE

执行以下命令，即可在 `dist/` 目录下生成可执行程序：

```bash
uv run pyinstaller --noconsole --onefile --collect-all zstandard --collect-all msgpack --name "EggParty-PC-Keyboard" gui.py
```
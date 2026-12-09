# 官方 CLI 检测器来源

上游：[easyeda/easyeda-cli-skill](https://github.com/easyeda/easyeda-cli-skill)

固定提交：`becfd43ab17d6456d0d42347324ac88e72c54651`（2026-12-07）。

本目录的 `detect-easyeda-cli.ps1`、`.sh`、`.cmd` 从上游 `scripts/` 原样复制；`LICENSE` 为上游 Apache-2.0 许可证全文。未修改检测脚本，未将它们重新许可为 MIT；上游此提交未提供 NOTICE 文件。

本项目用 Python 入口保存检测输出。检测只查安装位置和运行 `--help`，不自动安装客户端、不更改 PATH、不选择用户工程。检测器列出多发行版时，按当前任务已指定的发行版选择 executable；没有指定且有歧义时再询问。检测成功只证明发现安装，使用前仍需 doctor、模式和会话检查。

Windows 检测已在本机执行；macOS/Linux 脚本随上游保留，尚未在对应平台实测。

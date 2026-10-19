# 上传与更新到 GitHub

最新版整理日期：2026-10-19。源码包包含前后端、独立 Worker、数据库迁移、示例 PDF、角色素材、本地千问入口、API 配置、白板、测试和运行文档。

## Mac 最简单的方式

1. 打开原工程或解压最新版源码包，进入 `cicada-app`。
2. 双击 **上传到GitHub.command**。换电脑时先安装 [GitHub CLI](https://cli.github.com/)；第一次使用按浏览器提示登录。
3. 输入现有仓库网址，例如 `https://github.com/AbugCcca/Cicada`。成功上传后，本机下次会记住这个目标，回车即可继续更新。
4. 完成后查看窗口里的仓库链接和远程提交核对结果。

现有仓库的公开/私有状态不变。更新从远程默认分支克隆一份独立副本，在已有提交上追加新提交；不强制推送，不删除远程额外文件。源码同路径文件以本机最新版为准。原工程的 Git 状态、课程、课件和学习记录保持不变。上传代码不会自动部署网站。

如果双击无法运行，在工程文件夹的终端执行：

```bash
bash 上传到GitHub.command
```

指定已有仓库，可跳过仓库输入：

```bash
bash 上传到GitHub.command --repo AbugCcca/Cicada
```

明确需要**新建**另一仓库时使用 `bash 上传到GitHub.command --new`，按提示选择仓库名和可见性；默认私有。现有同名仓库会停止，不会覆盖。

## 文件、检查与重试

排除密钥、`.env`、学习数据库、上传课件、会议记录、原始音频、模型权重、依赖、构建和日志；原数据留在原工程。`.env.example` 和自建示例资料保留。

上传准备保存在被忽略的 `.github-upload/` 中，包括干净源码、更新副本及本机记住的目标仓库。此目录不会进入 ZIP 或 GitHub。

登录失效、网络失败、远程分支有新提交或分支保护拒绝时，入口会显示错误并停止。解决后重新双击：脚本重新读取远程历史再更新，不会强制覆盖。GitHub 登录交给官方 CLI，不接收或保存 GitHub token。参见 [CLI 登录](https://cli.github.com/manual/gh_auth_login)和[克隆仓库](https://cli.github.com/manual/gh_repo_clone)。

`RELEASE-MANIFEST.json` 列出本次交付源码及 SHA-256。源码扫描检测常见 API token 和私钥格式，疑似命中时只显示文件名并停止；不能替代全面秘密审计。

重新打包（输出文件名不能与已有包重复）：

```bash
python3 scripts/package_release.py --output ../交付/Cicada-new-version.zip
```

离线检查，不连接 GitHub、不创建远程仓库：

```bash
bash 上传到GitHub.command --dry-run
python3 -m unittest discover -s scripts/tests -v
```

更新入口的离线测试包含：私有文件排除、疑似密钥阻断、符号链接阻断、本地提交、保留已有提交历史与远程额外文件、重复更新不产生空提交。
